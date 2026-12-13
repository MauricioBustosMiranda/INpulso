"""Pruebas de ventas con datos aislados; sin simular operaciones de base de datos."""
from uuid import uuid4
from uuid import UUID
import os
from concurrent.futures import ThreadPoolExecutor
import pytest
from decimal import Decimal
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.pos_models import Sale, SaleLine, SalePayment
from app.core.stock_models import StockBalance, StockMovement
from test_core import core_client  # noqa: F401


def setup_sale(client):
    auth={'Authorization':'Bearer a'}
    org=client.post('/api/v1/empresas',headers=auth,json={'nombre':'Prueba'}).json()['id']
    q='?empresa_id='+org
    branch=client.post('/api/v1/sucursales'+q,headers=auth,json={'codigo':'1','nombre':'Local'}).json()['id']
    product=client.post('/api/v1/productos'+q,headers=auth,json={'codigo':'SKU','nombre':'Producto','costo':100,'precio':200}).json()['id']
    assert client.post('/api/v1/inventario/movimientos'+q,headers=auth,json={'producto_id':product,'sucursal_id':branch,
        'cantidad':10,'motivo':'Inicial','solicitud_id':str(uuid4())}).status_code == 200
    cash=client.post('/api/v1/pos/cajas'+q,headers=auth,json={'nombre':'Caja','sucursal_id':branch}).json()['id']
    shift=client.post('/api/v1/pos/turnos/abrir'+q,headers=auth,json={'caja_id':cash,'fondo_inicial':1000}).json()['id']
    return auth,q,branch,product,shift


def test_sale_replay_discounts_payments_and_cash(core_client):
    client,engine,_=core_client
    auth,q,branch,product,shift=setup_sale(client)
    cart={'sucursal_id':branch,'productos':[{'producto_id':product,'cantidad':3,'promocion':'3x2'}]}
    preview=client.post('/api/v1/pos/carrito/calcular'+q,headers=auth,json=cart)
    assert preview.status_code == 200 and preview.json()['total'] == '400'
    assert client.get('/api/v1/productos'+q+'&sucursal_id='+branch,headers=auth).json()[0]['stock']==10
    payload={**cart,'turno_id':shift,'solicitud_id':str(uuid4()),'pagos':[
        {'medio':'efectivo','monto':'150','recibido':'200'},{'medio':'debito','monto':'250'}]}
    response=client.post('/api/v1/pos/ventas'+q,headers=auth,json=payload)
    assert response.status_code == 201, response.text
    assert client.post('/api/v1/pos/ventas'+q,headers=auth,json=payload).json() == response.json()
    changed={**payload,'pagos':[{'medio':'efectivo','monto':'400','recibido':'400'}]}
    assert client.post('/api/v1/pos/ventas'+q,headers=auth,json=changed).status_code == 409
    assert client.get('/api/v1/productos'+q+'&sucursal_id='+branch,headers=auth).json()[0]['stock']==7
    summary=client.get('/api/v1/pos/turnos/'+shift+'/resumen'+q,headers=auth).json()
    assert summary['efectivo_esperado']==1150 and summary['ventas_por_medio']=={'efectivo':150,'debito':250}
    with Session(engine) as db:
        assert len(list(db.scalars(select(Sale))))==1
        assert len(list(db.scalars(select(SaleLine))))==1
        assert len(list(db.scalars(select(SalePayment))))==2
        assert len(list(db.scalars(select(StockMovement))))==2
    closed=client.post('/api/v1/pos/turnos/'+shift+'/cerrar'+q,headers=auth,json={'efectivo_contado':1150})
    assert closed.status_code==200 and closed.json()['diferencia']==0
    assert client.post('/api/v1/pos/ventas'+q,headers=auth,json=payload).json()==response.json()
    payload['solicitud_id']=str(uuid4())
    assert client.post('/api/v1/pos/ventas'+q,headers=auth,json=payload).status_code==409


def test_rejected_sale_leaves_inventory_and_payments_unchanged(core_client):
    client,engine,_=core_client
    auth,q,branch,product,shift=setup_sale(client)
    body={'sucursal_id':branch,'turno_id':shift,'solicitud_id':str(uuid4()),
          'productos':[{'producto_id':product,'cantidad':2}], 'pagos':[{'medio':'efectivo','monto':'300','recibido':'300'}]}
    assert client.post('/api/v1/pos/ventas'+q,headers=auth,json=body).status_code==422
    body['productos'][0]['cantidad']=100
    assert client.post('/api/v1/pos/ventas'+q,headers=auth,json=body).status_code==409
    with Session(engine) as db:
        assert not list(db.scalars(select(Sale))) and not list(db.scalars(select(SalePayment)))
        assert list(db.scalars(select(StockBalance)))[0].cantidad==10


def test_partial_and_total_refunds_restore_only_sellable_stock(core_client):
    client,engine,_=core_client
    auth,q,branch,product,shift=setup_sale(client)
    sale=client.post('/api/v1/pos/ventas'+q,headers=auth,json={'sucursal_id':branch,'turno_id':shift,
        'solicitud_id':str(uuid4()),'productos':[{'producto_id':product,'cantidad':3,'promocion':'3x2'}],
        'pagos':[{'medio':'efectivo','monto':400,'recibido':400}]}).json()
    receipt=client.get('/api/v1/pos/ventas/'+sale['id']+'/comprobante'+q,headers=auth).json()
    line=receipt['productos'][0]['id']
    path='/api/v1/pos/ventas/'+sale['id']+'/devoluciones'+q
    body={'turno_id':shift,'solicitud_id':str(uuid4()),'motivo':'Cambio','medio':'efectivo',
          'productos':[{'detalle_venta_id':line,'cantidad':1,'apto':True}]}
    first=client.post(path,headers=auth,json=body)
    assert first.status_code==201 and first.json()['total']=='133'
    assert client.post(path,headers=auth,json=body).json()==first.json()
    body['solicitud_id']=str(uuid4());body['productos'][0]['cantidad']=3
    assert client.post(path,headers=auth,json=body).status_code==409
    body['solicitud_id']=str(uuid4());body['productos'][0]['cantidad']=2;body['productos'][0]['apto']=False
    last=client.post(path,headers=auth,json=body)
    assert last.status_code==201 and float(last.json()['total'])==267 and last.json()['estado']=='devuelta'
    assert client.get('/api/v1/productos'+q+'&sucursal_id='+branch,headers=auth).json()[0]['stock']==8
    summary=client.get('/api/v1/pos/turnos/'+shift+'/resumen'+q,headers=auth).json()
    assert summary['efectivo_esperado']==1000 and summary['devoluciones']==400


def test_sale_cancellation_is_compensating_and_idempotent(core_client):
    client,_,_=core_client
    auth,q,branch,product,shift=setup_sale(client)
    sale=client.post('/api/v1/pos/ventas'+q,headers=auth,json={'sucursal_id':branch,'turno_id':shift,'solicitud_id':str(uuid4()),
        'productos':[{'producto_id':product,'cantidad':1}],'pagos':[{'medio':'debito','monto':200}]}).json()
    body={'turno_id':shift,'solicitud_id':str(uuid4()),'motivo':'Error','medio':'debito','apto':True}
    path='/api/v1/pos/ventas/'+sale['id']+'/anular'+q
    first=client.post(path,headers=auth,json=body)
    assert first.status_code==201 and first.json()['estado']=='anulada'
    assert client.post(path,headers=auth,json=body).json()==first.json()
    assert client.post('/api/v1/pos/ventas/'+str(uuid4())+'/anular'+q,headers=auth,json=body).status_code==409
    assert client.get('/api/v1/productos'+q+'&sucursal_id='+branch,headers=auth).json()[0]['stock']==10


@pytest.mark.parametrize('line,discount_type,discount,expected',[
    ({'cantidad':4,'promocion':'2x1'},'ninguno',0,400),
    ({'cantidad':3,'promocion':'3x2'},'ninguno',0,400),
    ({'cantidad':2,'promocion':'precio','precio_promocional':150},'ninguno',0,300),
    ({'cantidad':2,'descuento_tipo':'monto','descuento':50},'porcentaje',10,315),
    ({'cantidad':2,'descuento_tipo':'porcentaje','descuento':25},'monto',20,280),
])
def test_server_promotions_and_discounts(core_client,line,discount_type,discount,expected):
    client,_,_=core_client
    auth,q,branch,product,_=setup_sale(client)
    response=client.post('/api/v1/pos/carrito/calcular'+q,headers=auth,json={'sucursal_id':branch,
        'productos':[{'producto_id':product,**line}],'descuento_tipo':discount_type,'descuento':discount})
    assert response.status_code==200, response.text
    assert Decimal(response.json()['total'])==expected


def test_zero_total_and_seller_cost_privacy(core_client):
    from app.core.model_v1 import Membership
    client,engine,users=core_client
    owner,q,branch,product,shift=setup_sale(client)
    free={'sucursal_id':branch,'turno_id':shift,'solicitud_id':str(uuid4()),
          'productos':[{'producto_id':product,'cantidad':1}], 'descuento_tipo':'porcentaje','descuento':100,'pagos':[]}
    result=client.post('/api/v1/pos/ventas'+q,headers=owner,json=free)
    assert result.status_code==201 and Decimal(result.json()['total'])==0
    sale_id=result.json()['id']
    seller={'Authorization':'Bearer b'}
    client.get('/api/v1/me',headers=seller)
    company=q.split('=',1)[1]
    with Session(engine) as db:
        db.add(Membership(usuario_id=UUID(users['b']),empresa_id=UUID(company),rol='vendedor'));db.commit()
    result=client.get('/api/v1/pos/ventas'+q+'&sucursal_id='+branch,headers=seller)
    assert result.status_code==200 and result.json()==[]
    assert client.get('/api/v1/pos/ventas/'+sale_id+q,headers=seller).status_code==404
    assert client.post('/api/v1/pos/carrito/calcular'+q,headers=seller,json={'sucursal_id':branch,'productos':free['productos'],
        'descuento_tipo':'porcentaje','descuento':10}).status_code==403
    cash=client.post('/api/v1/pos/cajas'+q,headers=owner,json={'nombre':'Vendedor','sucursal_id':branch,'asignado_id':users['b']}).json()['id']
    seller_shift=client.post('/api/v1/pos/turnos/abrir'+q,headers=seller,json={'caja_id':cash,'fondo_inicial':0}).json()['id']
    own=client.post('/api/v1/pos/ventas'+q,headers=seller,json={'sucursal_id':branch,'turno_id':seller_shift,'solicitud_id':str(uuid4()),
        'productos':[{'producto_id':product,'cantidad':1}],'pagos':[{'medio':'debito','monto':200}]})
    assert own.status_code==201
    receipt=client.get('/api/v1/pos/ventas/'+own.json()['id']+'/comprobante'+q,headers=seller).json()
    assert 'costo' not in receipt['venta'] and 'margen_bruto' not in receipt['venta']
    assert 'costo_unitario' not in receipt['productos'][0] and 'margen_bruto' not in receipt['productos'][0]


def test_configured_promotion_dates_and_historical_snapshot(core_client):
    client,_,_=core_client
    auth,q,branch,product,shift=setup_sale(client)
    promotion={'producto_id':product,'nombre':'Oferta QA','tipo':'2x1','activa':True,'inicio':'2099-01-01T00:00:00Z'}
    created=client.post('/api/v1/pos/promociones'+q,headers=auth,json=promotion)
    assert created.status_code==201,created.text
    promo_id=created.json()['id']
    cart={'sucursal_id':branch,'productos':[{'producto_id':product,'cantidad':2,'promocion_id':promo_id}]}
    assert client.post('/api/v1/pos/carrito/calcular'+q,headers=auth,json=cart).status_code==409
    promotion['inicio']=None
    assert client.patch('/api/v1/pos/promociones/'+promo_id+q,headers=auth,json=promotion).status_code==200
    body={**cart,'turno_id':shift,'solicitud_id':str(uuid4()),'pagos':[{'medio':'efectivo','monto':200,'recibido':200}]}
    sale=client.post('/api/v1/pos/ventas'+q,headers=auth,json=body)
    assert sale.status_code==201,sale.text
    promotion['nombre']='Oferta editada';promotion['activa']=False
    assert client.patch('/api/v1/pos/promociones/'+promo_id+q,headers=auth,json=promotion).status_code==200
    detail=client.get('/api/v1/pos/ventas/'+sale.json()['id']+'/comprobante'+q,headers=auth).json()
    assert detail['productos'][0]['promocion_nombre']=='Oferta QA'


def test_multiple_products_and_historical_prices(core_client):
    client,_,_=core_client
    auth,q,branch,product,shift=setup_sale(client)
    second=client.post('/api/v1/productos'+q,headers=auth,json={'codigo':'SEGUNDO','nombre':'Segundo','costo':50,'precio':100}).json()['id']
    client.post('/api/v1/inventario/movimientos'+q,headers=auth,json={'producto_id':second,'sucursal_id':branch,
        'cantidad':4,'motivo':'Inicial','solicitud_id':str(uuid4())})
    body={'sucursal_id':branch,'turno_id':shift,'solicitud_id':str(uuid4()),
          'productos':[{'producto_id':product,'cantidad':2},{'producto_id':second,'cantidad':3}],
          'descuento_tipo':'porcentaje','descuento':10,'pagos':[{'medio':'credito','monto':630}]}
    sale=client.post('/api/v1/pos/ventas'+q,headers=auth,json=body)
    assert sale.status_code==201,sale.text
    assert Decimal(sale.json()['total'])==630
    edited=client.patch('/api/v1/productos/'+product+q,headers=auth,json={'codigo':'SKU','nombre':'Cambiado','costo':200,'precio':350})
    assert edited.status_code==200
    receipt=client.get('/api/v1/pos/ventas/'+sale.json()['id']+'/comprobante'+q,headers=auth).json()
    first=next(line for line in receipt['productos'] if line['producto_id']==product)
    assert first['nombre']=='Producto' and Decimal(first['precio_original'])==200 and Decimal(first['costo_unitario'])==100
    assert sum(Decimal(line['neto']) for line in receipt['productos'])==Decimal(receipt['venta']['neto'])
    assert sum(Decimal(line['impuesto']) for line in receipt['productos'])==Decimal(receipt['venta']['impuesto'])
    history=client.get('/api/v1/pos/ventas'+q+'&sucursal_id='+branch+'&medio=credito&folio='+sale.json()['folio'],headers=auth)
    assert len(history.json())==1 and history.json()[0]['id']==sale.json()['id']


def test_postgres_concurrent_sales():
    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine
    from app.core.database import session
    from app.core.model_v1 import Company, Membership, Profile
    from app.core.security import Identity, identity
    from app.main import app
    from test_postgres_stock import isolated_database
    if not isolated_database(): pytest.skip('Requiere PostgreSQL aislado de QA')
    engine=create_engine(os.environ['DATABASE_URL'],pool_size=8)
    actor=Identity(id=uuid4(),email='sales-qa@example.invalid',nombre='QA')
    with Session(engine) as db:
        db.add(Profile(**actor.model_dump()))
        company=Company(nombre='QA Ventas',razon_social='',rut='',rubro='',contacto='')
        db.add(company);db.flush()
        db.add(Membership(usuario_id=actor.id,empresa_id=company.id,rol='propietario'));db.commit()
        org=str(company.id)
    def connection():
        with Session(engine) as db: yield db
    app.dependency_overrides[session]=connection
    app.dependency_overrides[identity]=lambda:actor
    try:
        with TestClient(app) as c:
            q='?empresa_id='+org
            branch=c.post('/api/v1/sucursales'+q,json={'codigo':'a','nombre':'Local'}).json()['id']
            product=c.post('/api/v1/productos'+q,json={'codigo':'x','nombre':'X','precio':200,'costo':100}).json()['id']
            c.post('/api/v1/inventario/movimientos'+q,json={'producto_id':product,'sucursal_id':branch,'cantidad':1,'motivo':'Inicial','solicitud_id':str(uuid4())})
            cash=c.post('/api/v1/pos/cajas'+q,json={'nombre':'Caja','sucursal_id':branch}).json()['id']
            shift=c.post('/api/v1/pos/turnos/abrir'+q,json={'caja_id':cash,'fondo_inicial':0}).json()['id']
            cash2=c.post('/api/v1/pos/cajas'+q,json={'nombre':'Caja dos','sucursal_id':branch}).json()['id']
            shift2=c.post('/api/v1/pos/turnos/abrir'+q,json={'caja_id':cash2,'fondo_inicial':0}).json()['id']
            def sale(index):
                return c.post('/api/v1/pos/ventas'+q,json={'sucursal_id':branch,'turno_id':(shift,shift2)[index],'solicitud_id':str(uuid4()),
                    'productos':[{'producto_id':product,'cantidad':1}],'pagos':[{'medio':'efectivo','monto':200,'recibido':200}]}).status_code
            with ThreadPoolExecutor(max_workers=2) as pool:
                statuses=list(pool.map(sale,range(2)))
            assert sorted(statuses)==[201,409]
            assert c.get('/api/v1/productos'+q+'&sucursal_id='+branch).json()[0]['stock']==0
            with Session(engine) as db:
                sales=list(db.scalars(select(Sale).where(Sale.empresa_id==company.id)))
                assert len(sales)==1
                sale_id=str(sales[0].id)
                sale_shift=str(sales[0].turno_id)
            receipt=c.get('/api/v1/pos/ventas/'+sale_id+'/comprobante'+q).json()
            line_id=receipt['productos'][0]['id']
            def refund(_):
                return c.post('/api/v1/pos/ventas/'+sale_id+'/devoluciones'+q,json={'turno_id':sale_shift,
                    'solicitud_id':str(uuid4()),'motivo':'QA','medio':'efectivo',
                    'productos':[{'detalle_venta_id':line_id,'cantidad':1,'apto':True}]}).status_code
            with ThreadPoolExecutor(max_workers=2) as pool:
                refunds=list(pool.map(refund,range(2)))
            assert sorted(refunds)==[201,409]
            assert c.get('/api/v1/productos'+q+'&sucursal_id='+branch).json()[0]['stock']==1
            def sell_again():
                return c.post('/api/v1/pos/ventas'+q,json={'sucursal_id':branch,'turno_id':shift2,'solicitud_id':str(uuid4()),
                    'productos':[{'producto_id':product,'cantidad':1}],'pagos':[{'medio':'debito','monto':200}]}).status_code
            def close_register():
                return c.post('/api/v1/pos/turnos/'+shift2+'/cerrar'+q,json={'efectivo_contado':0}).status_code
            with ThreadPoolExecutor(max_workers=2) as pool:
                future_sale=pool.submit(sell_again);future_close=pool.submit(close_register)
                sale_status,close_status=future_sale.result(),future_close.result()
            assert close_status==200 and sale_status in (201,409)
            assert c.get('/api/v1/productos'+q+'&sucursal_id='+branch).json()[0]['stock']==(0 if sale_status==201 else 1)
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
