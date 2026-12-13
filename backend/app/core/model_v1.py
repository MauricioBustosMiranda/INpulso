"""Initial schema, shared with the immutable 0001 migration."""
from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint, MetaData, UniqueConstraint, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    metadata = MetaData(schema="inpulso_core")


class Profile(Base):
    __tablename__ = "usuarios"
    id: Mapped[UUID] = mapped_column(primary_key=True)
    email: Mapped[str]
    nombre: Mapped[str]
    creado: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Company(Base):
    __tablename__ = "empresas"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    nombre: Mapped[str]
    razon_social: Mapped[str]
    rut: Mapped[str]
    rubro: Mapped[str]
    contacto: Mapped[str]
    creado: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Membership(Base):
    __tablename__ = "usuarios_empresa"
    __table_args__ = (CheckConstraint("rol IN ('propietario','encargado','analista','vendedor')"),)
    usuario_id: Mapped[UUID] = mapped_column(ForeignKey(Profile.id), primary_key=True)
    empresa_id: Mapped[UUID] = mapped_column(ForeignKey(Company.id), primary_key=True)
    rol: Mapped[str]


class Branch(Base):
    __tablename__ = "sucursales"
    __table_args__ = (UniqueConstraint("empresa_id", "codigo"),)
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    empresa_id: Mapped[UUID] = mapped_column(ForeignKey(Company.id))
    codigo: Mapped[str]
    nombre: Mapped[str]
    descripcion: Mapped[str]
    direccion: Mapped[str]
    comuna: Mapped[str]
    region: Mapped[str]
    formato: Mapped[str]
    horario: Mapped[str]
    superficie_m2: Mapped[float | None]
    cajas: Mapped[int | None]
    latitud: Mapped[float | None]
    longitud: Mapped[float | None]
    creado: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class BranchAccess(Base):
    __tablename__ = "accesos_sucursal"
    __table_args__ = (ForeignKeyConstraint(["usuario_id", "empresa_id"],
                       ["inpulso_core.usuarios_empresa.usuario_id", "inpulso_core.usuarios_empresa.empresa_id"]),)
    usuario_id: Mapped[UUID] = mapped_column(primary_key=True)
    empresa_id: Mapped[UUID] = mapped_column(primary_key=True)
    sucursal_id: Mapped[UUID] = mapped_column(ForeignKey(Branch.id), primary_key=True)
