"""Concurrency checks for a disposable PostgreSQL database."""
import os
from concurrent.futures import ThreadPoolExecutor
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.core.database import session
from app.core.model_v1 import Company, Membership, Profile
from app.core.security import Identity, identity
from app.core.stock_models import StockBalance, StockMovement, IdempotentOperation, Purchase
from app.main import app


def isolated_database():
    if not os.getenv("DATABASE_URL"):
        return False
    url = make_url(os.environ["DATABASE_URL"])
    return url.host == "127.0.0.1" and url.port == 55473 and url.username == "fase1_qa"


@pytest.mark.skipif(not isolated_database(), reason="Requires disposable PostgreSQL on port 55473")
def test_concurrent_stock_changes():
    engine = create_engine(os.environ["DATABASE_URL"], pool_size=8)
    actor = Identity(id=uuid4(), email="test@example.invalid", nombre="Prueba")
    with Session(engine) as db:
        db.add(Profile(**actor.model_dump()))
        org = Company(nombre="Prueba", razon_social="", rut="", rubro="", contacto="")
        db.add(org)
        db.flush()
        db.add(Membership(usuario_id=actor.id, empresa_id=org.id, rol="propietario"))
        db.commit()
        org_id = str(org.id)

    def get_session():
        with Session(engine) as db:
            yield db
    app.dependency_overrides[session] = get_session
    app.dependency_overrides[identity] = lambda: actor
    try:
        with TestClient(app) as client:
            query = "?empresa_id=" + org_id
            branch = client.post("/api/v1/sucursales"+query, json={"nombre":"Local","codigo":"1"}).json()["id"]
            product = client.post("/api/v1/productos"+query,
                                  json={"codigo":"TEST","nombre":"Producto","costo":100,"precio":200}).json()["id"]
            common = {"producto_id":product, "sucursal_id":branch, "motivo":"Prueba", "cantidad":10}
            response = client.post("/api/v1/inventario/movimientos"+query, json={**common,"solicitud_id":str(uuid4())})
            assert response.status_code == 200
            # Cambiar solo la identidad de la petición: el analista no puede escribir.
            analyst = Identity(id=uuid4(), email="analyst@example.invalid", nombre="Analista")
            with Session(engine) as db:
                db.add(Profile(**analyst.model_dump()))
                db.flush()
                db.add(Membership(usuario_id=analyst.id, empresa_id=org.id, rol="analista"))
                db.commit()
                def stock_snapshot():
                    balance = db.get(StockBalance, (UUID(product), UUID(branch)))
                    return (balance.cantidad, len(list(db.scalars(select(StockMovement.id)))),
                            len(list(db.scalars(select(IdempotentOperation.solicitud_id)))),
                            len(list(db.scalars(select(Purchase.id)))))
                before = stock_snapshot()
            app.dependency_overrides[identity] = lambda: analyst
            rejected = client.post('/api/v1/inventario/movimientos'+query,
                json={**common,'solicitud_id':str(uuid4())})
            assert rejected.status_code == 403
            with Session(engine) as db:
                after = stock_snapshot()
            assert after == before
            app.dependency_overrides[identity] = lambda: actor
            common["cantidad"] = -7
            def sell(_):
                return client.post("/api/v1/inventario/movimientos"+query,
                                   json={**common, "solicitud_id":str(uuid4())}).status_code
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(sell, range(2)))
            assert sorted(results) == [200, 409]
            assert client.get("/api/v1/productos"+query+"&sucursal_id="+branch).json()[0]["stock"] == 3
            same = {**common, "cantidad":1, "solicitud_id":str(uuid4())}
            def retry(_):
                return client.post("/api/v1/inventario/movimientos"+query, json=same).json()
            with ThreadPoolExecutor(max_workers=2) as pool:
                responses = list(pool.map(retry, range(2)))
            assert {x["duplicado"] for x in responses} == {True, False}
            assert client.get("/api/v1/productos"+query+"&sucursal_id="+branch).json()[0]["stock"] == 4
            destination = client.post("/api/v1/sucursales"+query, json={"nombre":"Destino","codigo":"2"}).json()["id"]
            def transfer(_):
                return client.post("/api/v1/inventario/transferencias"+query,
                    json={"producto_id":product,"origen_id":branch,"destino_id":destination,
                          "cantidad":3,"solicitud_id":str(uuid4())}).status_code
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(transfer, range(2)))
            assert sorted(results) == [201, 409]
            assert client.get("/api/v1/productos"+query+"&sucursal_id="+branch).json()[0]["stock"] == 1
            assert client.get("/api/v1/productos"+query+"&sucursal_id="+destination).json()[0]["stock"] == 3
            count = {"producto_id":product,"sucursal_id":branch,"cantidad":8,
                     "motivo":"Conteo","solicitud_id":str(uuid4())}
            def repeat_count(_):
                return client.post("/api/v1/inventario/conteos"+query,json=count).json()
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(repeat_count, range(2)))
            assert results[0] == results[1] == {"cantidad":8,"ajuste":7}
            transfer_request = {"producto_id":product,"origen_id":branch,"destino_id":destination,
                                "cantidad":2,"solicitud_id":str(uuid4())}
            def repeat_transfer(_):
                return client.post("/api/v1/inventario/transferencias"+query,json=transfer_request).json()
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(repeat_transfer, range(2)))
            assert results[0] == results[1]
            assert client.get("/api/v1/productos"+query+"&sucursal_id="+branch).json()[0]["stock"] == 6
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
