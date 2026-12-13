"""Tokens reales emitidos por dos instancias aisladas de Supabase Auth."""
import base64
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import session
from app.core.model_v1 import Base
from app.main import app

AUTH_A = os.getenv("INPULSO_AUTH_A")
AUTH_B = os.getenv("INPULSO_AUTH_B")
TARGET = os.getenv("INPULSO_TARGET_URL")
TARGET_KEY = os.getenv("INPULSO_TARGET_KEY")


@pytest.mark.skipif(not all((AUTH_A, AUTH_B, TARGET, TARGET_KEY)), reason="Requiere dos emisores Supabase Auth aislados")
def test_issued_expired_and_foreign_tokens(monkeypatch):
    def signup(base, email):
        response = httpx.post(base+"/signup",json={"email":email,"password":"isolated-password-123"},timeout=15)
        response.raise_for_status()
        result = httpx.post(base+"/token?grant_type=password",json={"email":email,"password":"isolated-password-123"},timeout=15)
        result.raise_for_status()
        return result.json()["access_token"]

    class Proxy(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != "/auth/v1/user":
                self.send_error(404)
                return
            response = httpx.get(AUTH_A+"/user",headers={"Authorization":self.headers.get("Authorization","")},timeout=8)
            self.send_response(response.status_code)
            self.send_header("Content-Type","application/json")
            self.end_headers()
            self.wfile.write(response.content)

        def log_message(self, format, *args):
            pass

    proxy=ThreadingHTTPServer(("127.0.0.1",0),Proxy)
    thread=threading.Thread(target=proxy.serve_forever,daemon=True)
    thread.start()
    dbengine=create_engine("sqlite://",poolclass=StaticPool,connect_args={"check_same_thread":False},
                           execution_options={"schema_translate_map":{"inpulso_core":None}})
    Base.metadata.create_all(dbengine)
    def database():
        with Session(dbengine) as db:
            yield db
    app.dependency_overrides[session]=database
    try:
        monkeypatch.setenv("SUPABASE_URL",f"http://127.0.0.1:{proxy.server_port}")
        monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY","local")
        with TestClient(app) as client:
            token=signup(AUTH_A,"qa-a@example.com")
            header={"Authorization":"Bearer "+token}
            assert client.get("/api/v1/empresas",headers=header).status_code == 200
            parts=token.split(".")
            claims=json.loads(base64.urlsafe_b64decode(parts[1]+"="*(-len(parts[1])%4)))
            tampered=parts[0]+"."+parts[1]+"."+("A" if parts[2][0]!="A" else "B")+parts[2][1:]
            assert client.get("/api/v1/empresas",headers={"Authorization":"Bearer "+tampered}).status_code == 401
            delay=max(0,claims["exp"]-time.time()+2)
            assert delay <= 30
            time.sleep(delay)
            original_status=httpx.get(AUTH_A+"/user",headers=header,timeout=8).status_code
            assert original_status in (401,403)
            assert client.get("/api/v1/empresas",headers=header).status_code == 401
            foreign=signup(AUTH_B,"qa-b@example.com")
            foreign_header={"Authorization":"Bearer "+foreign}
            assert httpx.get(AUTH_B+"/user",headers=foreign_header,timeout=8).status_code == 200
            assert client.get("/api/v1/empresas",headers=foreign_header).status_code == 401
            monkeypatch.setenv("SUPABASE_URL",TARGET.rstrip("/"))
            monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY",TARGET_KEY)
            assert client.get("/api/v1/empresas",headers=foreign_header).status_code == 401
    finally:
        app.dependency_overrides.clear()
        dbengine.dispose()
        proxy.shutdown()
        proxy.server_close()
