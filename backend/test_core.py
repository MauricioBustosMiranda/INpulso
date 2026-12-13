from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import session
from app.core.model_v1 import Base, Membership
from app.core import security
from app.main import app


@pytest.fixture
def core_client(monkeypatch):
    engine = create_engine("sqlite://", poolclass=StaticPool,
                           connect_args={"check_same_thread": False},
                           execution_options={"schema_translate_map": {"inpulso_core": None}})
    Base.metadata.create_all(engine)
    def connection():
        with Session(engine) as conn:
            yield conn
    app.dependency_overrides[session] = connection
    monkeypatch.setenv("SUPABASE_URL", "https://test.invalid")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "test")
    ids = {token: str(uuid4()) for token in ("a", "b", "c", "d", "e", "admin")}
    def validate(url, headers, timeout):
        token = headers["Authorization"].split()[-1]
        if token not in ids:
            return httpx.Response(401)
        return httpx.Response(200, json={"id": ids[token], "role": "authenticated",
            "email": token+"@example.org", "email_confirmed_at":"2026-01-01"})
    monkeypatch.setattr(security.httpx, "get", validate)
    with TestClient(app) as client:
        yield client, engine, ids
    app.dependency_overrides.clear()
    engine.dispose()


def test_isolation_and_roles(core_client):
    client, engine, ids = core_client
    a, b = ({"Authorization":"Bearer "+t} for t in ("a","b"))
    assert client.get("/api/v1/health").json()["status"] == "ok"
    assert client.get("/api/v1/me").status_code == 401
    assert client.get("/api/v1/me", headers={"Authorization":"Bearer invalid"}).status_code == 401
    assert client.get("/api/v1/me", headers={"Authorization":"Bearer expired"}).status_code == 401
    assert client.get("/api/v1/empresas", headers=a).json() == []
    org = client.post("/api/v1/empresas", headers=a, json={"nombre":"Centro"}).json()["id"]
    client.post("/api/v1/empresas", headers=b, json={"nombre":"Sur"})
    path = "/api/v1/sucursales?empresa_id="+org
    data = {"codigo":"001","nombre":"Local","comuna":"Talca"}
    assert client.post(path, headers=a, json=data).status_code == 201
    assert client.post(path, headers=a, json=data).status_code == 409
    assert client.get(path, headers=b).status_code == 404
    assert client.post(path, headers=b, json=data).status_code == 404
    assert len(client.get("/api/v1/empresas", headers=b).json()) == 1
    members = "/api/v1/empresas/"+org+"/usuarios"
    payload = {"usuario_id":ids["b"], "rol":"analista"}
    assert client.post(members, headers=b, json=payload).status_code == 404
    assert client.post(members, headers=a, json=payload).status_code == 201
    assert client.post(members, headers=a, json=payload).status_code == 409
    assert client.post(members, headers=b, json=payload).status_code == 403
    assert len(client.get("/api/v1/empresas", headers=b).json()) == 2
    assert client.get(path, headers=b).json()[0]["comuna"] == "Talca"
    assert client.post(path, headers=b, json=data).status_code == 403
    assert client.get("/products", headers=a).status_code == 404


def test_stock_isolation_and_movements(core_client):
    client, _, ids = core_client
    a, b = ({"Authorization": "Bearer " + token} for token in ("a", "b"))
    company_a = client.post("/api/v1/empresas", headers=a, json={"nombre": "A"}).json()["id"]
    company_b = client.post("/api/v1/empresas", headers=b, json={"nombre": "B"}).json()["id"]
    branch = client.post(f"/api/v1/sucursales?empresa_id={company_a}", headers=a,
                         json={"codigo": "1", "nombre": "Local"}).json()["id"]
    path = f"/api/v1/productos?empresa_id={company_a}"
    data = {"codigo": "123", "nombre": "Arroz", "costo": 500, "precio": 900}
    product = client.post(path, headers=a, json=data)
    assert product.status_code == 201
    assert client.post(path, headers=a, json=data).status_code == 409
    assert client.get(path + f"&sucursal_id={branch}", headers=b).status_code == 404
    assert client.get(f"/api/v1/productos?empresa_id={company_b}&sucursal_id={branch}", headers=b).status_code == 404
    move = f"/api/v1/inventario/movimientos?empresa_id={company_a}"
    body = {"producto_id": product.json()["id"], "sucursal_id": branch, "cantidad": 5, "motivo": "Recepción", "solicitud_id":str(uuid4())}
    assert client.post(move, headers=a, json=body).json()["cantidad"] == 5
    body["cantidad"] = -6
    body["solicitud_id"] = str(uuid4())
    assert client.post(move, headers=a, json=body).status_code == 409
    assert client.get(path + f"&sucursal_id={branch}", headers=a).json()[0]["stock"] == 5
    assert client.post(move, headers=b, json=body).status_code == 404


def test_barcode_lookup_respects_company_and_handles_missing(core_client, monkeypatch):
    client, _, _ = core_client
    a = {"Authorization": "Bearer a"}
    b = {"Authorization": "Bearer b"}
    company_a = client.post("/api/v1/empresas", headers=a, json={"nombre": "A"}).json()["id"]
    company_b = client.post("/api/v1/empresas", headers=b, json={"nombre": "B"}).json()["id"]
    product = {"codigo": "7801234567890", "nombre": "Producto A", "costo": 100, "precio": 200}
    client.post(f"/api/v1/productos?empresa_id={company_a}", headers=a, json=product)
    validate_user = security.httpx.get
    def mock_get(url, *args, **kwargs):
        if url.startswith("https://go-upc.com/"):
            return httpx.Response(404)
        return validate_user(url, *args, **kwargs)
    monkeypatch.setattr("app.api.v1.stock.httpx.get", mock_get)
    path = "/api/v1/catalogo/buscar?codigo=7801234567890&empresa_id="
    assert client.get(path + company_a, headers=a).json()["origen"] == "empresa"
    assert client.get(path + company_a, headers=b).status_code == 404
    assert client.get(path + company_b, headers=b).json()["origen"] == "no_encontrado"


def test_public_barcode_page_parser():
    from app.services.go_upc import ProductPage
    parser = ProductPage()
    parser.feed('''<h1 class="product-name"> Café &amp; leche </h1>
        <figure class="product-image mobile"><img src="https://example.com/item.jpg"></figure>
        <table><tr><td class="metadata-label">EAN</td><td>7801234567890</td></tr>
        <tr><td>Brand</td><td>Marca</td></tr><tr><td>Category</td><td>Bebidas</td></tr></table>''')
    assert parser.product("7801234567890") == {"codigo": "7801234567890",
        "nombre": "Café & leche", "marca": "Marca", "categoria": "Bebidas",
        "ean": "7801234567890", "imagen_url": "https://example.com/item.jpg"}
    assert ProductPage().product("123") is None


def test_external_lookup_unavailable(core_client, monkeypatch):
    client, _, _ = core_client
    auth = {"Authorization":"Bearer a"}
    org = client.post("/api/v1/empresas",headers=auth,json={"nombre":"Empresa"}).json()["id"]
    validate_user = security.httpx.get
    def broken(url, *args, **kwargs):
        if url.startswith("https://go-upc.com/"):
            raise httpx.ConnectError("offline")
        return validate_user(url, *args, **kwargs)
    monkeypatch.setattr("app.api.v1.stock.httpx.get", broken)
    response=client.get("/api/v1/catalogo/buscar?empresa_id="+org+"&codigo=7801234567890",headers=auth)
    assert response.status_code==503


@pytest.mark.parametrize("role", ["propietario", "encargado", "analista", "vendedor"])
def test_core_roles_cannot_self_escalate(core_client, role):
    from uuid import UUID
    client, engine, users = core_client
    owner={"Authorization":"Bearer a"}
    member={"Authorization":"Bearer b"}
    third={"Authorization":"Bearer c"}
    org=client.post("/api/v1/empresas",headers=owner,json={"nombre":"Empresa"}).json()["id"]
    query="?empresa_id="+org
    branch=client.post("/api/v1/sucursales"+query,headers=owner,json={"codigo":"1","nombre":"Principal"}).json()["id"]
    client.get("/api/v1/me",headers=member)
    client.get("/api/v1/me",headers=third)
    with Session(engine) as db:
        db.add(Membership(usuario_id=UUID(users["b"]),empresa_id=UUID(org),rol=role))
        db.commit()
    assert client.get("/api/v1/empresas",headers=member).status_code==200
    assert client.get("/api/v1/sucursales"+query,headers=member).status_code==200
    created=client.post("/api/v1/sucursales"+query,headers=member,json={"codigo":"2","nombre":"Otra"})
    assert created.status_code==(201 if role=="propietario" else 403)
    added=client.post("/api/v1/empresas/"+org+"/usuarios",headers=member,json={"usuario_id":users["c"],"rol":"analista"})
    assert added.status_code==(201 if role=="propietario" else 403)
    restrictions=client.post("/api/v1/empresas/"+org+"/accesos-sucursal",headers=member,
                             json={"usuario_id":users["c"],"sucursales":[branch]})
    assert restrictions.status_code==(200 if role=="propietario" else 403)
    assert client.get("/api/v1/catalogo/administracion",headers=member).status_code==403


def test_purchase_receipt_and_transfer(core_client):
    client, _, _ = core_client
    auth = {"Authorization": "Bearer a"}
    org = client.post("/api/v1/empresas", headers=auth, json={"nombre": "Empresa"}).json()["id"]
    query = "?empresa_id=" + org
    branch_a = client.post("/api/v1/sucursales"+query, headers=auth, json={"codigo":"1","nombre":"A"}).json()["id"]
    branch_b = client.post("/api/v1/sucursales"+query, headers=auth, json={"codigo":"2","nombre":"B"}).json()["id"]
    product = client.post("/api/v1/productos"+query, headers=auth, json={"codigo":"321","nombre":"Arroz","costo":100,"precio":200}).json()["id"]
    supplier = client.post("/api/v1/proveedores"+query, headers=auth, json={"nombre":"Proveedor"}).json()["id"]
    purchase = client.post("/api/v1/compras"+query, headers=auth, json={"sucursal_id":branch_a,
        "proveedor_id":supplier,"productos":[{"producto_id":product,"cantidad":5,"costo":120}]}).json()["id"]
    path = "/api/v1/compras/"+purchase+"/recibir"+query
    assert client.post(path, headers=auth).status_code == 200
    assert client.post(path, headers=auth).status_code == 200
    data = {"producto_id":product,"origen_id":branch_a,"destino_id":branch_b,"cantidad":2,"solicitud_id":str(uuid4())}
    assert client.post("/api/v1/inventario/transferencias"+query, headers=auth, json=data).status_code == 201
    assert client.get("/api/v1/productos"+query+"&sucursal_id="+branch_a, headers=auth).json()[0]["stock"] == 3
    assert client.get("/api/v1/productos"+query+"&sucursal_id="+branch_b, headers=auth).json()[0]["stock"] == 2
    history = client.get("/api/v1/productos/"+product+"/historial"+query, headers=auth).json()
    assert sorted(x["costo"] for x in history["costos"]) == [100,120]


def test_import_atomic_and_repeat(core_client):
    client, _, _ = core_client
    auth = {"Authorization": "Bearer a"}
    org = client.post("/api/v1/empresas", headers=auth, json={"nombre": "Empresa"}).json()["id"]
    path = "/api/v1/importaciones/productos?empresa_id=" + org
    data = {"contenido": "codigo,nombre,costo,precio\n123,Arroz,100,200\n456,Leche,200,300"}
    assert client.post(path, headers=auth, json=data).json()["importados"] == 2
    assert client.post(path, headers=auth, json=data).status_code == 409


def test_movement_retry_minimum_and_count(core_client):
    client, _, _ = core_client
    auth = {"Authorization": "Bearer a"}
    org = client.post("/api/v1/empresas", headers=auth, json={"nombre": "A"}).json()["id"]
    query = "?empresa_id=" + org
    branch = client.post("/api/v1/sucursales"+query, headers=auth, json={"codigo":"1","nombre":"Local"}).json()["id"]
    product = client.post("/api/v1/productos"+query, headers=auth, json={"codigo":"123","nombre":"Arroz","costo":100,"precio":200}).json()["id"]
    movement = {"producto_id":product,"sucursal_id":branch,"cantidad":5,"motivo":"Recepción","solicitud_id":str(uuid4())}
    first = client.post("/api/v1/inventario/movimientos"+query, headers=auth, json=movement).json()
    second = client.post("/api/v1/inventario/movimientos"+query, headers=auth, json=movement).json()
    assert first["duplicado"] is False and second["duplicado"] is True
    assert first["movimiento_id"] == second["movimiento_id"]
    movement["cantidad"] = 6
    assert client.post("/api/v1/inventario/movimientos"+query, headers=auth, json=movement).status_code == 409
    assert client.post("/api/v1/inventario/minimo"+query, headers=auth,
                       json={"producto_id":product,"sucursal_id":branch,"minimo":4}).json()["minimo"] == 4
    count = client.post("/api/v1/inventario/conteos"+query, headers=auth,
                        json={"producto_id":product,"sucursal_id":branch,"cantidad":3,"motivo":"Revisión","solicitud_id":str(uuid4())})
    assert count.json() == {"cantidad":3,"ajuste":-2}
    row = client.get("/api/v1/productos"+query+"&sucursal_id="+branch, headers=auth).json()[0]
    assert row["stock"] == 3 and row["minimo"] == 4


def test_restricted_branches(core_client):
    client, _, users = core_client
    owner = {"Authorization":"Bearer a"}
    analyst = {"Authorization":"Bearer b"}
    org = client.post("/api/v1/empresas", headers=owner, json={"nombre":"Empresa"}).json()["id"]
    query = "?empresa_id="+org
    first = client.post("/api/v1/sucursales"+query, headers=owner, json={"codigo":"1","nombre":"Uno"}).json()["id"]
    second = client.post("/api/v1/sucursales"+query, headers=owner, json={"codigo":"2","nombre":"Dos"}).json()["id"]
    client.get("/api/v1/me", headers=analyst)
    client.post("/api/v1/empresas/"+org+"/usuarios", headers=owner, json={"usuario_id":users["b"],"rol":"analista"})
    result = client.post("/api/v1/empresas/"+org+"/accesos-sucursal", headers=owner,
                         json={"usuario_id":users["b"],"sucursales":[first]})
    assert result.status_code == 200
    assert [row["id"] for row in client.get("/api/v1/sucursales"+query,headers=analyst).json()] == [first]
    assert client.get("/api/v1/productos"+query+"&sucursal_id="+second, headers=analyst).status_code == 404
    assert client.get("/api/v1/inventario/movimientos"+query+"&sucursal_id="+second, headers=analyst).status_code == 404


@pytest.mark.parametrize("role,write_status", [("encargado",404), ("analista",403), ("vendedor",403)])
def test_restricted_branch_writes_and_purchases(core_client, role, write_status):
    client, _, users = core_client
    owner, manager = ({"Authorization":"Bearer "+token} for token in ("a","b"))
    org=client.post("/api/v1/empresas",headers=owner,json={"nombre":"Empresa"}).json()["id"]
    q="?empresa_id="+org
    allowed=client.post("/api/v1/sucursales"+q,headers=owner,json={"codigo":"1","nombre":"Uno"}).json()["id"]
    denied=client.post("/api/v1/sucursales"+q,headers=owner,json={"codigo":"2","nombre":"Dos"}).json()["id"]
    product=client.post("/api/v1/productos"+q,headers=owner,json={"codigo":"A","nombre":"Producto","costo":1,"precio":2}).json()["id"]
    supplier=client.post("/api/v1/proveedores"+q,headers=owner,json={"nombre":"Proveedor"}).json()["id"]
    purchase=client.post("/api/v1/compras"+q,headers=owner,json={"sucursal_id":denied,"proveedor_id":supplier,
        "productos":[{"producto_id":product,"cantidad":1,"costo":1}]}).json()["id"]
    client.get("/api/v1/me",headers=manager)
    client.post("/api/v1/empresas/"+org+"/usuarios",headers=owner,json={"usuario_id":users["b"],"rol":role})
    client.post("/api/v1/empresas/"+org+"/accesos-sucursal",headers=owner,json={"usuario_id":users["b"],"sucursales":[allowed]})
    checks=[
        ("/api/v1/inventario/movimientos",{"producto_id":product,"sucursal_id":denied,"cantidad":1,"motivo":"X","solicitud_id":str(uuid4())}),
        ("/api/v1/inventario/minimo",{"producto_id":product,"sucursal_id":denied,"minimo":1}),
        ("/api/v1/inventario/conteos",{"producto_id":product,"sucursal_id":denied,"cantidad":1,"motivo":"X","solicitud_id":str(uuid4())}),
        ("/api/v1/inventario/transferencias",{"producto_id":product,"origen_id":allowed,"destino_id":denied,"cantidad":1,"solicitud_id":str(uuid4())}),
        ("/api/v1/compras",{"sucursal_id":denied,"proveedor_id":supplier,"productos":[{"producto_id":product,"cantidad":1,"costo":1}]}),
        ("/api/v1/compras/"+purchase+"/recibir",{}),
    ]
    for path,body in checks:
        assert client.post(path+q,headers=manager,json=body).status_code == write_status, path
    assert client.get("/api/v1/compras"+q,headers=manager).json()==[]
    assert client.get("/api/v1/productos"+q+"&sucursal_id="+denied,headers=manager).status_code==404
    assert client.get("/api/v1/inventario/movimientos"+q+"&sucursal_id="+denied,headers=manager).status_code==404


def test_excel_and_csv_preview(core_client):
    import base64
    import io
    from openpyxl import Workbook
    client, _, _ = core_client
    auth = {"Authorization": "Bearer a"}
    org = client.post("/api/v1/empresas", headers=auth, json={"nombre":"Empresa"}).json()["id"]
    path = "/api/v1/importaciones/productos/vista-previa?empresa_id="+org
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["codigo", "nombre", "costo", "precio"])
    sheet.append(["00123", "Arroz", 0, 200])
    sheet.append(["00123", "Duplicado", 10, 200])
    buffer = io.BytesIO()
    workbook.save(buffer)
    encoded = base64.b64encode(buffer.getvalue()).decode()
    result = client.post(path, headers=auth, json={"formato":"xlsx","contenido":encoded})
    assert result.status_code == 200
    assert result.json()["filas"][0]["codigo"] == "00123"
    assert result.json()["filas"][0]["error"] == ""
    assert result.json()["filas"][1]["error"]
    csv_result = client.post(path, headers=auth, json={"formato":"csv","contenido":"codigo,nombre,costo,precio\n00123,Arroz,0,200"})
    assert csv_result.json()["filas"][0]["codigo"] == "00123"


def test_idempotent_count_and_transfer_after_later_changes(core_client):
    client, _, _ = core_client
    auth = {"Authorization":"Bearer a"}
    org = client.post("/api/v1/empresas", headers=auth, json={"nombre":"Empresa"}).json()["id"]
    q = "?empresa_id="+org
    a = client.post("/api/v1/sucursales"+q,headers=auth,json={"codigo":"A","nombre":"A"}).json()["id"]
    b = client.post("/api/v1/sucursales"+q,headers=auth,json={"codigo":"B","nombre":"B"}).json()["id"]
    p = client.post("/api/v1/productos"+q,headers=auth,json={"codigo":"ABC","nombre":"Arroz","costo":100,"precio":200}).json()["id"]
    count = {"producto_id":p,"sucursal_id":a,"cantidad":10,"motivo":"Revisión","solicitud_id":str(uuid4())}
    assert client.post("/api/v1/inventario/conteos"+q,headers=auth,json=count).json()["ajuste"] == 10
    transfer = {"producto_id":p,"origen_id":a,"destino_id":b,"cantidad":3,"solicitud_id":str(uuid4())}
    first = client.post("/api/v1/inventario/transferencias"+q,headers=auth,json=transfer).json()
    assert client.post("/api/v1/inventario/conteos"+q,headers=auth,json=count).json()["ajuste"] == 10
    assert client.post("/api/v1/inventario/transferencias"+q,headers=auth,json=transfer).json() == first
    assert client.get("/api/v1/productos"+q+"&sucursal_id="+a,headers=auth).json()[0]["stock"] == 7
    assert client.get("/api/v1/productos"+q+"&sucursal_id="+b,headers=auth).json()[0]["stock"] == 3
    transfer["cantidad"] = 4
    assert client.post("/api/v1/inventario/transferencias"+q,headers=auth,json=transfer).status_code == 409


def test_master_access_is_explicit(core_client, monkeypatch):
    client, _, users = core_client
    a = {"Authorization":"Bearer a"}
    b = {"Authorization":"Bearer b"}
    payload = {"codigo":"12345678","nombre":"Producto","origen":"autorizado","estado_validacion":"pendiente"}
    monkeypatch.setenv("INPULSO_ADMIN_IDS", users["a"])
    assert client.get("/api/v1/catalogo/administracion",headers=b).status_code == 403
    assert client.post("/api/v1/catalogo/administracion",headers=b,json=payload).status_code == 403
    created = client.post("/api/v1/catalogo/administracion",headers=a,json=payload)
    assert created.status_code == 201
    assert client.patch("/api/v1/catalogo/administracion/"+created.json()["id"],headers=b,json=payload).status_code == 403
    assert client.get("/api/v1/catalogo/administracion",headers=a).json()[0]["nombre"] == "Producto"
    payload["nombre"] = "Actualizado"
    assert client.patch("/api/v1/catalogo/administracion/"+created.json()["id"],headers=a,json=payload).status_code == 200
    client.post("/api/v1/empresas",headers=b,json={"nombre":"Empresa de nuevo propietario"})
    assert client.post("/api/v1/catalogo/administracion",headers=b,json=payload).status_code == 403


@pytest.mark.parametrize("role,read_cost,can_write", [
    ("propietario", True, True), ("encargado", True, True),
    ("analista", True, False), ("vendedor", False, False),
])
def test_stock_role_permissions(core_client, role, read_cost, can_write):
    from uuid import UUID
    client, engine, users = core_client
    owner = {"Authorization":"Bearer a"}
    member = {"Authorization":"Bearer b"}
    org = client.post("/api/v1/empresas", headers=owner, json={"nombre":"A"}).json()["id"]
    query = "?empresa_id="+org
    branch = client.post("/api/v1/sucursales"+query, headers=owner, json={"codigo":"1","nombre":"A"}).json()["id"]
    other_branch = client.post("/api/v1/sucursales"+query, headers=owner, json={"codigo":"2","nombre":"B"}).json()["id"]
    product = client.post("/api/v1/productos"+query, headers=owner,
                          json={"codigo":"test","nombre":"Arroz","costo":100,"precio":200}).json()["id"]
    supplier = client.post("/api/v1/proveedores"+query, headers=owner, json={"nombre":"Inicial"}).json()["id"]
    purchase = client.post("/api/v1/compras"+query, headers=owner, json={"sucursal_id":branch,
        "proveedor_id":supplier,"productos":[{"producto_id":product,"cantidad":1,"costo":100}]}).json()["id"]
    client.get("/api/v1/me", headers=member)
    with Session(engine) as db:
        db.add(Membership(usuario_id=UUID(users["b"]),empresa_id=UUID(org),rol=role))
        db.commit()
    row = client.get("/api/v1/productos"+query+"&sucursal_id="+branch,headers=member).json()[0]
    assert ("costo" in row) == read_cost
    detail=client.get("/api/v1/productos/"+product+query,headers=member).json()
    lookup=client.get("/api/v1/catalogo/buscar"+query+"&codigo=test",headers=member).json()
    assert ("costo" in detail) == read_cost
    assert ("costo" in lookup["producto"]) == read_cost
    history = client.get("/api/v1/productos/"+product+"/historial"+query,headers=member)
    assert history.status_code == (200 if read_cost else 403)
    for path in ["/api/v1/categorias", "/api/v1/proveedores", "/api/v1/compras",
                 "/api/v1/catalogo/buscar"+query+"&codigo=test",
                 "/api/v1/inventario/movimientos"+query+"&sucursal_id="+branch]:
        full_path = path if "?" in path else path+query
        assert client.get(full_path,headers=member).status_code == 200
    endpoints = [
        ("/api/v1/productos",{"codigo":"new","nombre":"Nuevo","costo":1,"precio":2}),
        ("/api/v1/categorias",{"nombre":"Categoría"}),
        ("/api/v1/proveedores",{"nombre":"Proveedor"}),
        ("/api/v1/inventario/movimientos",{"producto_id":product,"sucursal_id":branch,"cantidad":1,"motivo":"Prueba","solicitud_id":str(uuid4())}),
        ("/api/v1/inventario/conteos",{"producto_id":product,"sucursal_id":branch,"cantidad":1,"motivo":"Prueba","solicitud_id":str(uuid4())}),
        ("/api/v1/inventario/minimo",{"producto_id":product,"sucursal_id":branch,"minimo":1}),
        ("/api/v1/importaciones/productos",{"contenido":"codigo,nombre,costo,precio\nx,Producto,1,2"}),
        ("/api/v1/importaciones/productos/vista-previa",{"formato":"csv","contenido":"codigo,nombre,costo,precio\ny,Producto,1,2"}),
        ("/api/v1/compras",{"sucursal_id":branch,"proveedor_id":supplier,"productos":[{"producto_id":product,"cantidad":1,"costo":100}]}),
        ("/api/v1/compras/"+purchase+"/recibir",{}),
    ]
    for path, body in endpoints:
        status = client.post(path+query,headers=member,json=body).status_code
        assert (status < 300) if can_write else (status == 403)
    product_patch = client.patch("/api/v1/productos/"+product+query,headers=member,json={"codigo":"test","nombre":"Arroz","costo":100,"precio":200})
    supplier_patch = client.patch("/api/v1/proveedores/"+supplier+query,headers=member,json={"nombre":"Actualizado"})
    assert product_patch.status_code == (200 if can_write else 403)
    assert supplier_patch.status_code == (200 if can_write else 403)
    transfer = client.post("/api/v1/inventario/transferencias"+query,headers=member,
                           json={"producto_id":product,"origen_id":branch,"destino_id":other_branch,"cantidad":1,"solicitud_id":str(uuid4())})
    assert transfer.status_code == (201 if can_write else 403)


def test_stock_endpoints_require_authentication(core_client):
    client, _, _ = core_client
    identifier = str(uuid4())
    q = "?empresa_id=" + identifier
    paths = [
        ("GET","/api/v1/catalogo/administracion"),
        ("POST","/api/v1/catalogo/administracion"),
        ("PATCH","/api/v1/catalogo/administracion/"+identifier),
        ("GET","/api/v1/catalogo/buscar"+q+"&codigo=123"),
        ("GET","/api/v1/categorias"+q), ("POST","/api/v1/categorias"+q),
        ("GET","/api/v1/productos"+q+"&sucursal_id="+identifier),
        ("POST","/api/v1/productos"+q), ("GET","/api/v1/productos/"+identifier+q),
        ("PATCH","/api/v1/productos/"+identifier+q),
        ("GET","/api/v1/productos/"+identifier+"/historial"+q),
        ("POST","/api/v1/importaciones/productos"+q),
        ("POST","/api/v1/importaciones/productos/vista-previa"+q),
        ("GET","/api/v1/inventario/movimientos"+q+"&sucursal_id="+identifier),
        ("POST","/api/v1/inventario/movimientos"+q),
        ("POST","/api/v1/inventario/minimo"+q), ("POST","/api/v1/inventario/conteos"+q),
        ("POST","/api/v1/inventario/transferencias"+q),
        ("GET","/api/v1/proveedores"+q), ("POST","/api/v1/proveedores"+q),
        ("PATCH","/api/v1/proveedores/"+identifier+q),
        ("GET","/api/v1/compras"+q), ("POST","/api/v1/compras"+q),
        ("POST","/api/v1/compras/"+identifier+"/recibir"+q),
    ]
    for method, path in paths:
        assert client.request(method, path, json={}).status_code == 401, (method, path)


@pytest.mark.parametrize("token", [None, "invalid", "expired"])
def test_all_private_openapi_routes_require_authentication(core_client, token):
    client, _, _ = core_client
    identifier = str(uuid4())
    schema = app.openapi()["paths"]
    for template, methods in schema.items():
        if template == "/api/v1/health":
            continue
        path = template
        for parameter in ("empresa_id", "producto_id", "product_id", "proveedor_id", "compra_id"):
            path = path.replace("{"+parameter+"}", identifier)
        separator = "&" if "?" in path else "?"
        path += separator+"empresa_id="+identifier+"&sucursal_id="+identifier+"&codigo=123"
        for method in methods:
            headers = {"Authorization":"Bearer "+token} if token else {}
            response=client.request(method.upper(),path,json={},headers=headers)
            assert response.status_code == 401, (method,path,response.status_code)


@pytest.mark.parametrize("role", ["propietario", "encargado", "analista", "vendedor"])
def test_foreign_company_and_identifier_manipulation(core_client, role):
    from uuid import UUID
    client, engine, users = core_client
    a, b = ({"Authorization":"Bearer "+token} for token in ("a","b"))
    org_a=client.post("/api/v1/empresas",headers=a,json={"nombre":"A"}).json()["id"]
    org_b=client.post("/api/v1/empresas",headers=b,json={"nombre":"B"}).json()["id"]
    qa,qb="?empresa_id="+org_a,"?empresa_id="+org_b
    branch_a=client.post("/api/v1/sucursales"+qa,headers=a,json={"codigo":"A","nombre":"A"}).json()["id"]
    branch_b=client.post("/api/v1/sucursales"+qb,headers=b,json={"codigo":"B","nombre":"B"}).json()["id"]
    product_a=client.post("/api/v1/productos"+qa,headers=a,json={"codigo":"A","nombre":"A","costo":1,"precio":2}).json()["id"]
    product_b=client.post("/api/v1/productos"+qb,headers=b,json={"codigo":"B","nombre":"B","costo":1,"precio":2}).json()["id"]
    supplier_a=client.post("/api/v1/proveedores"+qa,headers=a,json={"nombre":"A"}).json()["id"]
    category_a=client.post("/api/v1/categorias"+qa,headers=a,json={"nombre":"A"}).json()["id"]
    supplier_b=client.post("/api/v1/proveedores"+qb,headers=b,json={"nombre":"B"}).json()["id"]
    purchase_a=client.post("/api/v1/compras"+qa,headers=a,json={"sucursal_id":branch_a,"proveedor_id":supplier_a,
        "productos":[{"producto_id":product_a,"cantidad":1,"costo":1}]}).json()["id"]
    with Session(engine) as db:
        db.get(Membership,(UUID(users["b"]),UUID(org_b))).rol=role
        db.commit()
    checks=[
        ("GET","/api/v1/productos"+qa+"&sucursal_id="+branch_a,None),
        ("GET","/api/v1/productos/"+product_a+qa,None),
        ("PATCH","/api/v1/productos/"+product_a+qa,{"codigo":"A","nombre":"A","costo":1,"precio":2}),
        ("GET","/api/v1/productos/"+product_a+"/historial"+qa,None),
        ("GET","/api/v1/catalogo/buscar"+qa+"&codigo=A",None),
        ("GET","/api/v1/categorias"+qa,None),("POST","/api/v1/categorias"+qa,{"nombre":"X"}),
        ("GET","/api/v1/inventario/movimientos"+qa+"&sucursal_id="+branch_a,None),
        ("POST","/api/v1/inventario/movimientos"+qa,{"producto_id":product_a,"sucursal_id":branch_a,"cantidad":1,"motivo":"X","solicitud_id":str(uuid4())}),
        ("POST","/api/v1/inventario/minimo"+qa,{"producto_id":product_a,"sucursal_id":branch_a,"minimo":1}),
        ("POST","/api/v1/inventario/conteos"+qa,{"producto_id":product_a,"sucursal_id":branch_a,"cantidad":1,"motivo":"X","solicitud_id":str(uuid4())}),
        ("POST","/api/v1/inventario/transferencias"+qa,{"producto_id":product_a,"origen_id":branch_a,"destino_id":branch_b,"cantidad":1,"solicitud_id":str(uuid4())}),
        ("GET","/api/v1/proveedores"+qa,None),("POST","/api/v1/proveedores"+qa,{"nombre":"X"}),
        ("PATCH","/api/v1/proveedores/"+supplier_a+qa,{"nombre":"X"}),
        ("GET","/api/v1/compras"+qa,None),("POST","/api/v1/compras/"+purchase_a+"/recibir"+qa,{}),
        ("POST","/api/v1/compras"+qa,{"sucursal_id":branch_a,"proveedor_id":supplier_a,"productos":[{"producto_id":product_a,"cantidad":1,"costo":1}]}),
        ("POST","/api/v1/importaciones/productos"+qa,{"contenido":"codigo,nombre,costo,precio\nx,X,1,2"}),
        ("POST","/api/v1/importaciones/productos/vista-previa"+qa,{"formato":"csv","contenido":"codigo,nombre,costo,precio\nx,X,1,2"}),
    ]
    for method,path,body in checks:
        assert client.request(method,path,headers=b,json=body).status_code == 404, (method,path)
    assert client.get("/api/v1/productos"+qb+"&sucursal_id="+branch_a,headers=b).status_code==404
    denial=404 if role in ("propietario","encargado") else 403
    assert client.patch("/api/v1/productos/"+product_a+qb,headers=b,json={"codigo":"A","nombre":"X","costo":1,"precio":2}).status_code==denial
    assert client.post("/api/v1/categorias"+qb,headers=b,json={"nombre":"X","parent_id":category_a}).status_code==denial
    assert client.post("/api/v1/compras"+qb,headers=b,json={"sucursal_id":branch_b,"proveedor_id":supplier_a,"productos":[{"producto_id":product_b,"cantidad":1,"costo":1}]}).status_code==denial
    assert client.post("/api/v1/compras"+qb,headers=b,json={"sucursal_id":branch_b,"proveedor_id":supplier_b,"productos":[{"producto_id":product_a,"cantidad":1,"costo":1}]}).status_code==denial
