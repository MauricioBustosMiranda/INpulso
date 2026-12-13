"""Pruebas por ruta y rol: cada caso invoca el endpoint identificado."""
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.model_v1 import Base, Membership
from test_core import core_client  # noqa: F401
from test_authorization_matrix import MATRIX


@pytest.fixture
def scenario(core_client, monkeypatch):
    client, engine, users = core_client
    owner = {"Authorization": "Bearer a"}
    other = {"Authorization": "Bearer c"}
    org = client.post('/api/v1/empresas', headers=owner, json={'nombre': 'Empresa A'}).json()['id']
    foreign = client.post('/api/v1/empresas', headers=other, json={'nombre': 'Empresa B'}).json()['id']
    q = '?empresa_id=' + org
    def post(path, body):
        response = client.post('/api/v1/'+path+q, headers=owner, json=body)
        assert response.status_code < 300, response.text
        return response.json()['id']
    branch = post('sucursales', {'codigo':'1', 'nombre':'Uno'})
    branch2 = post('sucursales', {'codigo':'2', 'nombre':'Dos'})
    product = post('productos', {'codigo':'original', 'nombre':'Original', 'costo':100, 'precio':200})
    supplier = post('proveedores', {'nombre':'Proveedor'})
    purchase = post('compras', {'sucursal_id':branch, 'proveedor_id':supplier,
        'productos':[{'producto_id':product, 'cantidad':1, 'costo':100}]})
    r = client.post('/api/v1/inventario/movimientos'+q, headers=owner,
        json={'producto_id':product,'sucursal_id':branch,'cantidad':10,'motivo':'Inicial','solicitud_id':str(uuid4())})
    assert r.status_code == 200
    client.get('/api/v1/me', headers={'Authorization':'Bearer b'})
    client.get('/api/v1/me', headers={'Authorization':'Bearer d'})
    client.get('/api/v1/me', headers={'Authorization':'Bearer e'})
    with Session(engine) as db:
        db.add(Membership(usuario_id=UUID(users['b']), empresa_id=UUID(org), rol='analista'))
        db.add(Membership(usuario_id=UUID(users['d']), empresa_id=UUID(org), rol='analista'))
        db.commit()
    monkeypatch.setenv('INPULSO_ADMIN_IDS', users['admin'])
    master = client.post('/api/v1/catalogo/administracion', headers={'Authorization':'Bearer admin'},
        json={'codigo':'MASTER', 'nombre':'Maestro', 'origen':'autorizado','estado_validacion':'pendiente'}).json()['id']
    return locals()


def call_data(s, route):
    method, template = route
    path = template.format(empresa_id=s['org'], producto_id=s['product'], proveedor_id=s['supplier'],
                           compra_id=s['purchase'], product_id=s['master'])
    if '{empresa_id}' not in template and template not in ('/api/v1/me','/api/v1/empresas',
            '/api/v1/catalogo/administracion','/api/v1/catalogo/administracion/{product_id}'):
        path += s['q']
    product = {'codigo':'original','nombre':'Modificado','costo':100,'precio':200}
    bodies = {
      '/api/v1/empresas': {'nombre':'Nueva empresa'},
      '/api/v1/sucursales': {'codigo':'3','nombre':'Tres'},
      '/api/v1/empresas/{empresa_id}/usuarios': {'usuario_id':s['users']['e'],'rol':'analista'},
      '/api/v1/empresas/{empresa_id}/accesos-sucursal': {'usuario_id':s['users']['d'],'sucursales':[s['branch']]},
      '/api/v1/catalogo/administracion': {'codigo':'NEWMASTER','nombre':'Maestro','origen':'autorizado','estado_validacion':'pendiente'},
      '/api/v1/catalogo/administracion/{product_id}': {'codigo':'MASTER','nombre':'Modificado','origen':'autorizado','estado_validacion':'pendiente'},
      '/api/v1/categorias': {'nombre':'Categoria'},
      '/api/v1/productos': {'codigo':'nuevo','nombre':'Nuevo','costo':10,'precio':20},
      '/api/v1/productos/{producto_id}': product,
      '/api/v1/proveedores': {'nombre':'Nuevo proveedor'},
      '/api/v1/proveedores/{proveedor_id}': {'nombre':'Editado'},
      '/api/v1/importaciones/productos': {'contenido':'codigo,nombre,costo,precio\nnuevo,Producto,1,2'},
      '/api/v1/importaciones/productos/vista-previa': {'formato':'csv','contenido':'codigo,nombre,costo,precio\nnuevo,Producto,1,2'},
      '/api/v1/inventario/movimientos': {'producto_id':s['product'],'sucursal_id':s['branch'],'cantidad':1,'motivo':'Prueba','solicitud_id':str(uuid4())},
      '/api/v1/inventario/minimo': {'producto_id':s['product'],'sucursal_id':s['branch'],'minimo':1},
      '/api/v1/inventario/conteos': {'producto_id':s['product'],'sucursal_id':s['branch'],'cantidad':1,'motivo':'Prueba','solicitud_id':str(uuid4())},
      '/api/v1/inventario/transferencias': {'producto_id':s['product'],'origen_id':s['branch'],'destino_id':s['branch2'],'cantidad':1,'solicitud_id':str(uuid4())},
      '/api/v1/compras': {'sucursal_id':s['branch'],'proveedor_id':s['supplier'],'productos':[{'producto_id':s['product'],'cantidad':1,'costo':100}]},
    }
    if method == 'GET' and template in ('/api/v1/productos','/api/v1/inventario/movimientos'):
        path += '&sucursal_id='+s['branch']
    if template == '/api/v1/catalogo/buscar':
        path += '&codigo=original'
    return path, bodies.get(template, {})


def snapshot(engine):
    with engine.connect() as conn:
        return {table.name: sorted(map(str, conn.execute(select(table)).all()))
                for table in Base.metadata.sorted_tables}


@pytest.mark.parametrize('route', sorted(MATRIX), ids=lambda x: x[0]+' '+x[1])
@pytest.mark.parametrize('role', ['propietario','encargado','analista','vendedor'])
def test_route_roles(scenario, route, role):
    client, engine, users = (scenario[x] for x in ('client','engine','users'))
    with Session(engine) as db:
        db.get(Membership, (UUID(users['b']), UUID(scenario['org']))).rol = role
        db.commit()
    method, template = route
    path, body = call_data(scenario, route)
    owner_only = template in ('/api/v1/empresas/{empresa_id}/usuarios',
        '/api/v1/empresas/{empresa_id}/accesos-sucursal') or (method == 'POST' and template == '/api/v1/sucursales')
    admin_only = template.startswith('/api/v1/catalogo/administracion')
    writing = method in ('POST','PATCH') and template not in ('/api/v1/empresas',) and not owner_only and not admin_only
    denied = admin_only or (owner_only and role != 'propietario') or (writing and role not in ('propietario','encargado'))
    if template.endswith('/historial') and role == 'vendedor':
        denied = True
    before = snapshot(engine) if denied else None
    response = client.request(method, path, headers={'Authorization':'Bearer b'}, json=body)
    if denied:
        assert response.status_code == 403, (route, role, response.status_code, response.text)
        assert snapshot(engine) == before
    else:
        assert response.status_code < 300, (route, role, response.status_code, response.text)
        if role == 'vendedor' and method == 'GET' and template in ('/api/v1/productos','/api/v1/productos/{producto_id}','/api/v1/catalogo/buscar'):
            value = response.json()
            rows = value if isinstance(value, list) else [value.get('producto', value)]
            assert all('costo' not in row and 'margen' not in row for row in rows)


COMPANY_ROUTES = [route for route in sorted(MATRIX)
                  if route[1] not in ('/api/v1/me','/api/v1/empresas')
                  and not route[1].startswith('/api/v1/catalogo/administracion')]


@pytest.mark.parametrize('route', COMPANY_ROUTES, ids=lambda x: x[0]+' '+x[1])
def test_foreign_company_each_route(scenario, route):
    """El usuario pertenece a B; sustituir el ID por A nunca otorga acceso."""
    path, body = call_data(scenario, route)
    before = snapshot(scenario['engine'])
    result = scenario['client'].request(route[0], path, json=body, headers={'Authorization':'Bearer c'})
    assert result.status_code == 404, (route, result.status_code, result.text)
    assert snapshot(scenario['engine']) == before


@pytest.mark.parametrize('route', [r for r in sorted(MATRIX) if r[1].startswith('/api/v1/catalogo/administracion')],
                         ids=lambda x: x[0]+' '+x[1])
def test_global_administrator_each_route(scenario, route):
    path, body = call_data(scenario, route)
    result = scenario['client'].request(route[0], path, json=body, headers={'Authorization':'Bearer admin'})
    assert result.status_code < 300, (route, result.text)


@pytest.mark.parametrize('route', [r for r in sorted(MATRIX) if r[1] in (
    '/api/v1/productos/{producto_id}', '/api/v1/productos/{producto_id}/historial',
    '/api/v1/proveedores/{proveedor_id}', '/api/v1/compras/{compra_id}/recibir')],
    ids=lambda x: x[0]+' '+x[1])
@pytest.mark.parametrize('identifier_kind', ['foreign','missing'])
def test_resource_identifier_each_route(scenario, route, identifier_kind):
    client, org, foreign = (scenario[x] for x in ('client','org','foreign'))
    token = {'Authorization':'Bearer c'}
    if identifier_kind == 'missing':
        identifier = str(uuid4())
    elif 'producto_id' in route[1]:
        identifier = client.post('/api/v1/productos?empresa_id='+foreign,headers=token,
            json={'codigo':'ajeno','nombre':'Ajeno','costo':1,'precio':2}).json()['id']
    elif 'proveedor_id' in route[1]:
        identifier = client.post('/api/v1/proveedores?empresa_id='+foreign,headers=token,json={'nombre':'Ajeno'}).json()['id']
    else:
        branch = client.post('/api/v1/sucursales?empresa_id='+foreign,headers=token,json={'codigo':'B','nombre':'B'}).json()['id']
        product = client.post('/api/v1/productos?empresa_id='+foreign,headers=token,json={'codigo':'b','nombre':'B','costo':1,'precio':2}).json()['id']
        supplier = client.post('/api/v1/proveedores?empresa_id='+foreign,headers=token,json={'nombre':'B'}).json()['id']
        identifier = client.post('/api/v1/compras?empresa_id='+foreign,headers=token,json={'sucursal_id':branch,
            'proveedor_id':supplier,'productos':[{'producto_id':product,'cantidad':1,'costo':1}]}).json()['id']
    path, body = call_data(scenario, route)
    for key in ('product','supplier','purchase'):
        path = path.replace(scenario[key], identifier)
    before = snapshot(scenario['engine'])
    result = client.request(route[0],path,json=body,headers={'Authorization':'Bearer a'})
    assert result.status_code == 404, (route,identifier_kind,result.status_code,result.text)
    assert snapshot(scenario['engine']) == before


@pytest.mark.parametrize('route', [r for r in sorted(MATRIX) if r[1] in (
    '/api/v1/productos', '/api/v1/inventario/movimientos', '/api/v1/inventario/minimo',
    '/api/v1/inventario/conteos', '/api/v1/inventario/transferencias', '/api/v1/compras')
    and not (r[1] == '/api/v1/productos' and r[0] == 'POST')], ids=lambda x: x[0]+' '+x[1])
def test_restricted_branch_each_route(scenario, route):
    client, org, users = (scenario[x] for x in ('client','org','users'))
    owner = {'Authorization':'Bearer a'}
    with Session(scenario['engine']) as db:
        db.get(Membership,(UUID(users['b']),UUID(org))).rol = 'encargado'
        db.commit()
    assigned = client.post('/api/v1/empresas/'+org+'/accesos-sucursal',headers=owner,
        json={'usuario_id':users['b'],'sucursales':[scenario['branch']]})
    assert assigned.status_code == 200
    path, body = call_data(scenario,route)
    path = path.replace('sucursal_id='+scenario['branch'], 'sucursal_id='+scenario['branch2'])
    if 'sucursal_id' in body:
        body['sucursal_id'] = scenario['branch2']
    if 'destino_id' in body:
        body['destino_id'] = scenario['branch2']
    if route == ('GET','/api/v1/compras'):
        hidden = client.post('/api/v1/compras'+scenario['q'],headers=owner,json={'sucursal_id':scenario['branch2'],
            'proveedor_id':scenario['supplier'],'productos':[{'producto_id':scenario['product'],'cantidad':1,'costo':1}]}).json()['id']
        response = client.get(path,headers={'Authorization':'Bearer b'})
        assert response.status_code == 200 and hidden not in [row['id'] for row in response.json()]
        return
    before = snapshot(scenario['engine'])
    response = client.request(route[0],path,json=body,headers={'Authorization':'Bearer b'})
    assert response.status_code == 404, (route,response.status_code,response.text)
    assert snapshot(scenario['engine']) == before
    if route[1] == '/api/v1/inventario/transferencias':
        body['origen_id'], body['destino_id'] = body['destino_id'], body['origen_id']
        response = client.request(route[0],path,json=body,headers={'Authorization':'Bearer b'})
        assert response.status_code == 404
        assert snapshot(scenario['engine']) == before
