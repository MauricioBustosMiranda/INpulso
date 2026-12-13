from uuid import UUID
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import session
from app.core.model_v1 import Branch, BranchAccess, Company, Membership, Profile
from app.core.security import Identity, identity

router = APIRouter(prefix="/api/v1")


class Form(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, str_max_length=500, extra="forbid")


class CompanyForm(Form):
    nombre: str = Field(min_length=1)
    razon_social: str = ""
    rut: str = ""
    rubro: str = ""
    contacto: str = ""


class MemberForm(Form):
    usuario_id: UUID
    rol: Literal["encargado", "analista", "vendedor"]


class BranchAccessForm(Form):
    usuario_id: UUID
    sucursales: list[UUID] = Field(min_length=1)


class BranchForm(Form):
    codigo: str = Field(min_length=1, max_length=64)
    nombre: str = Field(min_length=1)
    descripcion: str = ""
    direccion: str = ""
    comuna: str = ""
    region: str = ""
    formato: str = ""
    horario: str = ""
    superficie_m2: float | None = Field(None, gt=0, allow_inf_nan=False)
    cajas: int | None = Field(None, ge=0)
    latitud: float | None = Field(None, ge=-90, le=90)
    longitud: float | None = Field(None, ge=-180, le=180)

    @model_validator(mode="after")
    def coordinate_pair(self):
        if (self.latitud is None) != (self.longitud is None):
            raise ValueError("Completa las dos coordenadas")
        return self


def profile(user: Identity = Depends(identity), db: Session = Depends(session)):
    insert = pg_insert if db.get_bind().dialect.name == "postgresql" else sqlite_insert
    stmt = insert(Profile).values(**user.model_dump())
    db.execute(stmt.on_conflict_do_update(index_elements=["id"], set_={
        "email": stmt.excluded.email, "nombre": stmt.excluded.nombre
    }))
    db.commit()
    return user


def membership(empresa_id: UUID, user: Identity = Depends(identity), db: Session = Depends(session)):
    link = db.get(Membership, (user.id, empresa_id))
    if link is None:
        raise HTTPException(404, "Empresa no disponible")
    return link


def record(row):
    return {col.name: getattr(row, col.name) for col in row.__table__.columns}


def allowed_branch(branch_id: UUID, link: Membership, db: Session):
    branch = db.get(Branch, branch_id)
    if not branch or branch.empresa_id != link.empresa_id:
        raise HTTPException(404, "Sucursal no disponible")
    if link.rol != "propietario":
        restrictions = list(db.scalars(select(BranchAccess.sucursal_id).where(
            BranchAccess.usuario_id == link.usuario_id, BranchAccess.empresa_id == link.empresa_id)))
        if restrictions and branch_id not in restrictions:
            raise HTTPException(404, "Sucursal no disponible")
    return branch


@router.get("/health")
def health(db: Session = Depends(session)):
    db.execute(select(Company.id).limit(1))
    return {"status": "ok", "mode": "core"}


@router.get("/me")
def me(user: Identity = Depends(profile)):
    return user


@router.get("/empresas")
def companies(user: Identity = Depends(identity), db: Session = Depends(session)):
    query = select(Company, Membership.rol).join(Membership).where(
        Membership.usuario_id == user.id).order_by(Company.nombre, Company.id)
    return [dict(record(company), rol=role) for company, role in db.execute(query)]


@router.post("/empresas", status_code=201)
def create_company(data: CompanyForm, user: Identity = Depends(profile), db: Session = Depends(session)):
    company = Company(**data.model_dump())
    db.add(company)
    db.flush()
    db.add(Membership(usuario_id=user.id, empresa_id=company.id, rol="propietario"))
    db.commit()
    return record(company)


@router.get("/sucursales")
def branches(link: Membership = Depends(membership), db: Session = Depends(session)):
    rows = list(db.scalars(select(Branch).where(Branch.empresa_id == link.empresa_id).order_by(Branch.nombre, Branch.id)))
    restrictions = list(db.scalars(select(BranchAccess.sucursal_id).where(
        BranchAccess.usuario_id == link.usuario_id, BranchAccess.empresa_id == link.empresa_id)))
    return [record(row) for row in rows if link.rol == "propietario" or not restrictions or row.id in restrictions]


@router.post("/empresas/{empresa_id}/accesos-sucursal")
def assign_branches(data: BranchAccessForm, link: Membership = Depends(membership), db: Session = Depends(session)):
    if link.rol != "propietario":
        raise HTTPException(403, "Se requiere rol de propietario")
    target = db.get(Membership, (data.usuario_id, link.empresa_id))
    if not target or target.rol == "propietario":
        raise HTTPException(404, "Usuario no disponible")
    ids = set(data.sucursales)
    rows = list(db.scalars(select(Branch.id).where(Branch.empresa_id == link.empresa_id, Branch.id.in_(ids))))
    if len(rows) != len(ids):
        raise HTTPException(404, "Sucursal no disponible")
    for entry in db.scalars(select(BranchAccess).where(BranchAccess.usuario_id == data.usuario_id, BranchAccess.empresa_id == link.empresa_id)):
        db.delete(entry)
    db.flush()
    db.add_all([BranchAccess(usuario_id=data.usuario_id, empresa_id=link.empresa_id, sucursal_id=value) for value in ids])
    db.commit()
    return {"sucursales": list(ids)}


@router.post("/empresas/{empresa_id}/usuarios", status_code=201)
def add_member(data: MemberForm, link: Membership = Depends(membership), db: Session = Depends(session)):
    if link.rol != "propietario":
        raise HTTPException(403, "Se requiere rol de propietario")
    if db.get(Profile, data.usuario_id) is None:
        raise HTTPException(404, "El usuario debe iniciar sesión primero")
    member = Membership(usuario_id=data.usuario_id, empresa_id=link.empresa_id, rol=data.rol)
    db.add(member)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "El usuario ya pertenece a la empresa")
    return record(member)


@router.post("/sucursales", status_code=201)
def create_branch(data: BranchForm, link: Membership = Depends(membership), db: Session = Depends(session)):
    if link.rol != "propietario":
        raise HTTPException(403, "Se requiere rol de propietario")
    branch = Branch(empresa_id=link.empresa_id, **data.model_dump())
    db.add(branch)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "El código de sucursal ya existe para esta empresa")
    return record(branch)
