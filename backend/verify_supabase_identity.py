"""Verificación de identidad Supabase sin imprimir credenciales."""
import base64
import hashlib
import hmac
import json
import os
from pathlib import Path
from uuid import uuid4

import httpx
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from app.core.security import identity
from app.api.v1.core import membership
from app.core.model_v1 import Base
from sqlalchemy import create_engine
from sqlalchemy.orm import Session


def encode(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def rejected(token):
    try:
        identity(HTTPAuthorizationCredentials(scheme="Bearer", credentials=token))
    except HTTPException as error:
        return error.status_code in (401, 403)
    return False


def main():
    url = os.environ["SUPABASE_URL"].rstrip("/")
    key = os.environ["SUPABASE_PUBLISHABLE_KEY"]
    if os.environ.get("INPULSO_TEST_PROJECT_CONFIRMED") != url:
        raise RuntimeError("Confirma la URL del proyecto independiente de pruebas")
    response = httpx.post(url + "/auth/v1/token?grant_type=password", headers={"apikey": key},
                          json={"email":os.environ["INPULSO_TEST_EMAIL"],"password":os.environ["INPULSO_TEST_PASSWORD"]},
                          timeout=15)
    if not response.is_success:
        try:
            code = response.json().get("error_code", "")
        except ValueError:
            code = ""
        if code == "invalid_credentials":
            raise RuntimeError("Supabase rechazó el correo o la contraseña. Revisa la cuenta usada para entrar a INpulso.")
        if code == "email_not_confirmed":
            raise RuntimeError("El correo todavía no ha sido confirmado en Supabase.")
        raise RuntimeError(f"Supabase rechazó el acceso (HTTP {response.status_code}, código {code or 'no disponible'}).")
    token = response.json()["access_token"]
    user = identity(HTTPAuthorizationCredentials(scheme="Bearer",credentials=token))
    assert user.email
    results = {"token_valido": True}
    print("Token válido: aprobado")
    database = create_engine("sqlite://", execution_options={"schema_translate_map":{"inpulso_core":None}})
    Base.metadata.create_all(database)
    try:
        with Session(database) as connection:
            try:
                membership(uuid4(), user, connection)
            except HTTPException as error:
                assert error.status_code == 404
            else:
                raise AssertionError("La empresa ajena fue accesible")
        print("Usuario sin pertenencia a empresa: aprobado")
        results["empresa_ajena"] = True
    finally:
        database.dispose()
    assert rejected("token-invalido")
    results["token_invalido"] = True
    print("Token inválido: aprobado")
    parts = token.split(".")
    altered = parts[0] + "." + parts[1] + "." + ("A" if parts[2][0] != "A" else "B") + parts[2][1:]
    assert rejected(altered)
    results["firma_manipulada"] = True
    print("Firma manipulada: aprobado")
    secret = os.environ.get("INPULSO_TEST_LEGACY_JWT_SECRET")
    header = json.loads(base64.urlsafe_b64decode(parts[0] + "="*(-len(parts[0])%4)))
    if secret and header.get("alg") == "HS256":
        payload=json.loads(base64.urlsafe_b64decode(parts[1] + "="*(-len(parts[1])%4)))
        payload["exp"]=1
        body=parts[0]+"."+encode(json.dumps(payload,separators=(",",":")).encode())
        signature=encode(hmac.new(secret.encode(),body.encode(),hashlib.sha256).digest())
        assert rejected(body+"."+signature)
        results["vencido_firmado"] = True
        print("Token vencido firmado: aprobado")
    else:
        print("Token vencido firmado: pendiente de secreto de pruebas compatible")
    other=os.environ.get("INPULSO_TEST_OTHER_PROJECT_TOKEN")
    if other:
        assert rejected(other)
        results["otro_proyecto"] = True
        print("Token de otro proyecto: aprobado")
    else:
        print("Token de otro proyecto: pendiente")
    output = os.getenv("INPULSO_TEST_RESULT_PATH")
    if output:
        Path(output).write_text(json.dumps(results), encoding="utf-8")


if __name__ == "__main__":
    main()
