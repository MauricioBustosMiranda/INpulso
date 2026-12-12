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
    ids = {token: str(uuid4()) for token in ("a", "b")}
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
