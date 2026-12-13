"""Entidades iniciales del POS; los importes son pesos enteros (CLP)."""
from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4
from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Numeric, UniqueConstraint, func, text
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


class Sale(Base):
    __tablename__ = 'pos_ventas'
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    empresa_id: Mapped[UUID] = mapped_column(ForeignKey(Company.id), index=True)
    sucursal_id: Mapped[UUID] = mapped_column(ForeignKey(Branch.id))
    caja_id: Mapped[UUID] = mapped_column(ForeignKey(CashRegister.id))
    turno_id: Mapped[UUID] = mapped_column(ForeignKey(CashShift.id), index=True)
    usuario_id: Mapped[UUID] = mapped_column(ForeignKey(Profile.id))
    solicitud_id: Mapped[UUID] = mapped_column(unique=True)
    folio: Mapped[str] = mapped_column(unique=True)
    subtotal: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    descuento: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    descuento_tipo: Mapped[str]
    descuento_valor: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    neto: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    impuesto: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    tasa_iva: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    referencia_tributaria: Mapped[str | None]
    total: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    costo: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    costo_neto: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    margen_bruto: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    estado: Mapped[str] = mapped_column(default='confirmada')
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class SaleLine(Base):
    __tablename__ = 'pos_detalle_ventas'
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    venta_id: Mapped[UUID] = mapped_column(ForeignKey(Sale.id), index=True)
    producto_id: Mapped[UUID] = mapped_column(ForeignKey('inpulso_core.productos_empresa.id'))
    nombre: Mapped[str]
    codigo: Mapped[str]
    cantidad: Mapped[int]
    precio_original: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    costo_unitario: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    promocion: Mapped[str]
    promocion_id: Mapped[UUID | None] = mapped_column(ForeignKey('inpulso_core.pos_promociones.id'))
    promocion_nombre: Mapped[str | None]
    precio_promocional: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    descuento_tipo: Mapped[str]
    descuento_valor: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    descuento_general: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    descuento: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    total: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    neto: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    impuesto: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    costo_neto: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    margen_bruto: Mapped[Decimal] = mapped_column(Numeric(18, 2))


class SalePayment(Base):
    __tablename__ = 'pos_pagos_venta'
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    venta_id: Mapped[UUID] = mapped_column(ForeignKey(Sale.id), index=True)
    medio: Mapped[str]
    monto: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    recibido: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    vuelto: Mapped[Decimal] = mapped_column(Numeric(18, 2))


class SaleRefund(Base):
    __tablename__ = 'pos_devoluciones'
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    empresa_id: Mapped[UUID] = mapped_column(ForeignKey(Company.id), index=True)
    venta_id: Mapped[UUID] = mapped_column(ForeignKey(Sale.id), index=True)
    turno_id: Mapped[UUID] = mapped_column(ForeignKey(CashShift.id), index=True)
    usuario_id: Mapped[UUID] = mapped_column(ForeignKey(Profile.id))
    solicitud_id: Mapped[UUID] = mapped_column(unique=True)
    motivo: Mapped[str]
    medio: Mapped[str]
    total: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class SaleRefundLine(Base):
    __tablename__ = 'pos_detalle_devoluciones'
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    devolucion_id: Mapped[UUID] = mapped_column(ForeignKey(SaleRefund.id), index=True)
    detalle_venta_id: Mapped[UUID] = mapped_column(ForeignKey(SaleLine.id), index=True)
    cantidad: Mapped[int]
    importe: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    apto: Mapped[bool]


class SalePromotion(Base):
    __tablename__ = 'pos_promociones'
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    empresa_id: Mapped[UUID] = mapped_column(ForeignKey(Company.id), index=True)
    producto_id: Mapped[UUID] = mapped_column(ForeignKey('inpulso_core.productos_empresa.id'), index=True)
    nombre: Mapped[str]
    tipo: Mapped[str]
    precio: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    inicio: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    fin: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    activa: Mapped[bool] = mapped_column(Boolean, default=True)
