"""Backend de pruebas de interfaz; requiere PostgreSQL aislado y nunca se usa en producción."""
import os
from uuid import UUID

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.core.database import session
from app.core.model_v1 import Branch, Company, Membership, Profile
from app.core.security import Identity, identity
from app.main import app

if os.environ.get("INPULSO_UI_TEST") != "1":
    raise RuntimeError("Este servidor solo está habilitado para una base aislada de pruebas")

url = make_url(os.environ["DATABASE_URL"])
if url.host != "127.0.0.1" or url.port != 55473 or url.username != "fase1_qa":
    raise RuntimeError("La base de interfaz debe ser el PostgreSQL aislado de pruebas")
engine = create_engine(url)
user = Identity(id=UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"), email="qa@example.invalid", nombre="Prueba")
company_id = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
branch_id = UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc")
other_id = UUID("dddddddd-dddd-4ddd-8ddd-dddddddddddd")

with Session(engine) as db:
    db.add(Profile(**user.model_dump()))
    db.add(Company(id=company_id, nombre="Empresa de prueba", razon_social="", rut="", rubro="", contacto=""))
    db.flush()
    db.add(Membership(usuario_id=user.id, empresa_id=company_id, rol="propietario"))
    for ident, code, name in [(branch_id,"A","Central"), (other_id,"B","Norte")]:
        db.add(Branch(id=ident,empresa_id=company_id,codigo=code,nombre=name,descripcion="",direccion="",
                      comuna="",region="",formato="",horario="",superficie_m2=None,cajas=None,latitud=None,longitud=None))
    db.commit()


def test_session():
    with Session(engine) as db:
        yield db


def test_identity(credentials: HTTPAuthorizationCredentials = Depends(HTTPBearer())):
    if credentials.credentials != "ui-test-token":
        raise HTTPException(401, "Sesión inválida")
    return user


app.dependency_overrides[session] = test_session
app.dependency_overrides[identity] = test_identity
