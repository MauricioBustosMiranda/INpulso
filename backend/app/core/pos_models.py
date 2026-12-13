"""Entidades iniciales del POS; los importes son pesos enteros (CLP)."""
from datetime import datetime
from uuid import UUID, uuid4
from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column
from app.core.model_v1 import Base, Branch, Company, Profile


class CashRegister(Base):
    __tablename__ = 'pos_cajas'
    __table_args__ = (UniqueConstraint('empresa_id', 'sucursal_id', 'nombre'),)
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    empresa_id: Mapped[UUID] = mapped_column(ForeignKey(Company.id), index=True)
    sucursal_id: Mapped[UUID] = mapped_column(ForeignKey(Branch.id))
    nombre: Mapped[str]
    asignado_id: Mapped[UUID | None] = mapped_column(ForeignKey(Profile.id))
    activa: Mapped[bool] = mapped_column(Boolean, default=True)


class CashShift(Base):
    __tablename__ = 'pos_turnos'
    __table_args__ = (CheckConstraint('fondo_inicial >= 0'),
        Index('uq_pos_turno_caja_abierto', 'caja_id', unique=True,
              postgresql_where=text("estado = 'abierto'"), sqlite_where=text("estado = 'abierto'")))
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    empresa_id: Mapped[UUID] = mapped_column(ForeignKey(Company.id), index=True)
    sucursal_id: Mapped[UUID] = mapped_column(ForeignKey(Branch.id))
    caja_id: Mapped[UUID] = mapped_column(ForeignKey(CashRegister.id))
    usuario_id: Mapped[UUID] = mapped_column(ForeignKey(Profile.id))
    fondo_inicial: Mapped[int]
    estado: Mapped[str] = mapped_column(default='abierto')
    abierto: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    cerrado: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    efectivo_contado: Mapped[int | None]
    efectivo_esperado: Mapped[int | None]
    diferencia: Mapped[int | None]


class CashMovement(Base):
    __tablename__ = 'pos_movimientos_caja'
    __table_args__ = (CheckConstraint('monto > 0'), CheckConstraint("tipo IN ('ingreso','retiro')"))
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    turno_id: Mapped[UUID] = mapped_column(ForeignKey(CashShift.id), index=True)
    usuario_id: Mapped[UUID] = mapped_column(ForeignKey(Profile.id))
    tipo: Mapped[str]
    monto: Mapped[int]
    motivo: Mapped[str]
    creado: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
