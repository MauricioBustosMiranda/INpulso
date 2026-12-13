"""Pruebas esenciales de cajas POS contra identidad simulada y base aislada."""
from uuid import UUID, uuid4
import pytest
from sqlalchemy.orm import Session
from app.core.model_v1 import Membership
from app.main import app
from test_core import core_client  # noqa: F401


def test_pos_route_inventory():
    expected = {('GET','/api/v1/pos/cajas'),('POST','/api/v1/pos/cajas'),('PATCH','/api/v1/pos/cajas/{caja_id}'),
        ('POST','/api/v1/pos/turnos/abrir'),('GET','/api/v1/pos/turnos/actual'),('GET','/api/v1/pos/turnos'),
        ('POST','/api/v1/pos/turnos/{turno_id}/movimientos'),
        ('GET','/api/v1/pos/turnos/{turno_id}/resumen'),('POST','/api/v1/pos/turnos/{turno_id}/cerrar'),
        ('POST','/api/v1/pos/carrito/calcular'),('POST','/api/v1/pos/ventas'),('GET','/api/v1/pos/ventas'),
        ('GET','/api/v1/pos/ventas/{venta_id}'),('GET','/api/v1/pos/ventas/{venta_id}/comprobante'),
        ('POST','/api/v1/pos/ventas/{venta_id}/devoluciones'),('POST','/api/v1/pos/ventas/{venta_id}/anular'),
        ('GET','/api/v1/pos/promociones'),('POST','/api/v1/pos/promociones'),('PATCH','/api/v1/pos/promociones/{promotion_id}')}
    found = {(method.upper(), path) for path, methods in app.openapi()['paths'].items()
             if path.startswith('/api/v1/pos/') for method in methods}
    assert found == expected


def test_cash_open_close_and_isolation(core_client):
    client, engine, users = core_client
    a, b = ({'Authorization':'Bearer '+token} for token in ('a','b'))
    org = client.post('/api/v1/empresas', headers=a, json={'nombre':'A'}).json()['id']
    foreign = client.post('/api/v1/empresas', headers=b, json={'nombre':'B'}).json()['id']
    q = '?empresa_id='+org
    branch = client.post('/api/v1/sucursales'+q,headers=a,json={'nombre':'Local','codigo':'1'}).json()['id']
    client.get('/api/v1/me',headers=b)
    with Session(engine) as db:
        db.add(Membership(usuario_id=UUID(users['b']),empresa_id=UUID(org),rol='vendedor'))
        db.commit()
    assert client.post('/api/v1/pos/cajas'+q, headers=b, json={'sucursal_id':branch,'nombre':'Caja'}).status_code == 403
    cash = client.post('/api/v1/pos/cajas'+q, headers=a,
                       json={'sucursal_id':branch,'nombre':'Caja','asignado_id':users['b']}).json()['id']
    assert client.get('/api/v1/pos/cajas?empresa_id='+foreign+'&sucursal_id='+branch,headers=b).status_code == 404
    opening = {'caja_id':cash,'fondo_inicial':20000}
    shift = client.post('/api/v1/pos/turnos/abrir'+q,headers=b,json=opening)
    assert shift.status_code == 201
    shift_id = shift.json()['id']
    assert client.patch('/api/v1/pos/cajas/'+cash+q,headers=a,json={'sucursal_id':branch,'nombre':'Caja',
        'asignado_id':users['b'],'activa':False}).status_code==409
    assert client.post('/api/v1/pos/turnos/abrir'+q,headers=a,json=opening).status_code == 409
    move = '/api/v1/pos/turnos/'+shift_id+'/movimientos'+q
    movement={'tipo':'retiro','monto':5000,'motivo':'Retiro','solicitud_id':str(uuid4())}
    assert client.post(move,headers=b,json=movement).status_code == 403
    first_move=client.post(move,headers=a,json=movement)
    assert first_move.status_code == 201
    assert client.post(move,headers=a,json=movement).json()==first_move.json()
    assert client.post(move,headers=a,json={**movement,'monto':1}).status_code==409
    summary = client.get('/api/v1/pos/turnos/'+shift_id+'/resumen'+q,headers=b)
    assert summary.json()['efectivo_esperado'] == 15000
    close = '/api/v1/pos/turnos/'+shift_id+'/cerrar'+q
    closed = client.post(close,headers=b,json={'efectivo_contado':14900})
    assert closed.status_code == 200 and closed.json()['diferencia'] == -100
    history = client.get('/api/v1/pos/turnos'+q+'&sucursal_id='+branch,headers=b)
    assert history.status_code == 200 and history.json()[0]['id'] == shift_id
    assert client.get('/api/v1/pos/turnos?empresa_id='+foreign+'&sucursal_id='+branch,headers=b).status_code == 404
    assert client.post(close,headers=b,json={'efectivo_contado':14900}).status_code == 409
    assert client.post(move,headers=a,json={'tipo':'ingreso','monto':1,'motivo':'Tarde','solicitud_id':str(uuid4())}).status_code == 409
    assert client.patch('/api/v1/pos/cajas/'+cash+q,headers=a,json={'sucursal_id':branch,'nombre':'Caja',
        'asignado_id':users['b'],'activa':False}).status_code==200
    assert client.post('/api/v1/pos/turnos/abrir'+q,headers=b,json=opening).status_code == 409
    assert client.patch('/api/v1/pos/cajas/'+cash+q,headers=a,json={'sucursal_id':branch,'nombre':'Caja',
        'asignado_id':users['b'],'activa':True}).status_code==200
    assert client.post('/api/v1/pos/turnos/abrir'+q,headers=b,json=opening).status_code == 201


@pytest.mark.parametrize('role', ['analista', 'vendedor'])
def test_pos_operating_permissions(core_client, role):
    client, engine, users = core_client
    owner = {'Authorization':'Bearer a'}
    member = {'Authorization':'Bearer b'}
    org = client.post('/api/v1/empresas',headers=owner,json={'nombre':'Empresa'}).json()['id']
    q = '?empresa_id='+org
    branch = client.post('/api/v1/sucursales'+q,headers=owner,json={'codigo':'1','nombre':'Local'}).json()['id']
    cash = client.post('/api/v1/pos/cajas'+q,headers=owner,json={'sucursal_id':branch,'nombre':'No asignada'}).json()['id']
    client.get('/api/v1/me',headers=member)
    with Session(engine) as db:
        db.add(Membership(usuario_id=UUID(users['b']),empresa_id=UUID(org),rol=role))
        db.commit()
    assigned=client.post('/api/v1/pos/cajas'+q,headers=owner,json={'sucursal_id':branch,'nombre':'Asignada','asignado_id':users['b']})
    assert assigned.status_code==(422 if role=='analista' else 201)
    assert client.post('/api/v1/pos/turnos/abrir'+q,headers=member,
        json={'caja_id':cash,'fondo_inicial':0}).status_code == 403


def test_simultaneous_open_in_postgres():
    """Solo se ejecuta con el PostgreSQL desechable restringido al puerto de QA."""
    import os
    from concurrent.futures import ThreadPoolExecutor
    from uuid import uuid4
    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine
    from app.core.database import session
    from app.core.model_v1 import Company, Profile
    from app.core.security import Identity, identity
    from test_postgres_stock import isolated_database

    if not isolated_database():
        pytest.skip('Requiere PostgreSQL desechable en 127.0.0.1:55473')
    engine = create_engine(os.environ['DATABASE_URL'])
    actor = Identity(id=uuid4(), email='pos@example.invalid', nombre='POS QA')
    with Session(engine) as db:
        db.add(Profile(**actor.model_dump()))
        org = Company(nombre='POS QA',razon_social='',rut='',rubro='',contacto='')
        db.add(org)
        db.flush()
        db.add(Membership(usuario_id=actor.id,empresa_id=org.id,rol='propietario'))
        db.commit()
        org_id = str(org.id)
    def connection():
        with Session(engine) as db:
            yield db
    app.dependency_overrides[session] = connection
    app.dependency_overrides[identity] = lambda: actor
    try:
        with TestClient(app) as client:
            q = '?empresa_id='+org_id
            branch = client.post('/api/v1/sucursales'+q,json={'codigo':'1','nombre':'Local'}).json()['id']
            cash = client.post('/api/v1/pos/cajas'+q,json={'nombre':'Caja','sucursal_id':branch}).json()['id']
            def open_once(_):
                return client.post('/api/v1/pos/turnos/abrir'+q,json={'caja_id':cash,'fondo_inicial':100}).status_code
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(open_once, range(2)))
            assert sorted(results) == [201,409]
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
