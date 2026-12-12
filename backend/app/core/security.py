import os
from uuid import UUID

import httpx
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

bearer = HTTPBearer(auto_error=False)


class Identity(BaseModel):
    id: UUID
    email: str
    nombre: str


def identity(token: HTTPAuthorizationCredentials | None = Depends(bearer)) -> Identity:
    if token is None:
        raise HTTPException(401, "Inicia sesión")
    url = os.environ["SUPABASE_URL"].rstrip("/")
    try:
        response = httpx.get(f"{url}/auth/v1/user", headers={
            "Authorization": f"Bearer {token.credentials}",
            "apikey": os.environ["SUPABASE_PUBLISHABLE_KEY"]
        }, timeout=8)
    except httpx.RequestError:
        raise HTTPException(503, "Servicio de identidad temporalmente inaccesible")
    if response.status_code in (401, 403):
        raise HTTPException(401, "Sesión inválida o vencida")
    if not response.is_success:
        raise HTTPException(503, "No se pudo validar la sesión")
    user = response.json()
    if user.get("role") != "authenticated" or not user.get("email_confirmed_at"):
        raise HTTPException(403, "Confirma tu correo para acceder")
    return Identity(id=user["id"], email=user["email"], nombre=(user.get("user_metadata") or {}).get("nombre", ""))
