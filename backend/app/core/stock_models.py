from datetime import datetime
from uuid import UUID, uuid4
from sqlalchemy import CheckConstraint, DateTime, ForeignKey, JSON, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column
from app.core.model_v1 import Base, Company, Branch


class StockProduct(Base):
    __tablename__ = "productos_empresa"
    __table_args__ = (UniqueConstraint("empresa_id", "codigo"), CheckConstraint("costo >= 0 AND precio > 0"))
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    empresa_id: Mapped[UUID] = mapped_column(ForeignKey(Company.id), index=True)
    codigo: Mapped[str]
    nombre: Mapped[str]
    categoria: Mapped[str] = mapped_column(default="")
    marca: Mapped[str] = mapped_column(default="")
    imagen_url: Mapped[str | None]
    ean: Mapped[str] = mapped_column(default="")
    costo: Mapped[int]
    precio: Mapped[int]
    activo: Mapped[bool] = mapped_column(default=True)
    creado: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class StockBalance(Base):
    __tablename__ = "inventario"
    __table_args__ = (CheckConstraint("cantidad >= 0"),)
    producto_id: Mapped[UUID] = mapped_column(ForeignKey(StockProduct.id), primary_key=True)
    sucursal_id: Mapped[UUID] = mapped_column(ForeignKey(Branch.id), primary_key=True)
    cantidad: Mapped[int] = mapped_column(default=0)
    minimo: Mapped[int] = mapped_column(default=0)


class StockMovement(Base):
    __tablename__ = "movimientos_stock"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    producto_id: Mapped[UUID] = mapped_column(ForeignKey(StockProduct.id), index=True)
    sucursal_id: Mapped[UUID] = mapped_column(ForeignKey(Branch.id))
    usuario_id: Mapped[UUID] = mapped_column()
    cantidad: Mapped[int]
    motivo: Mapped[str]
    solicitud_id: Mapped[UUID | None] = mapped_column(unique=True)
    creado: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MasterProduct(Base):
    __tablename__ = "catalogo_maestro"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    nombre: Mapped[str]
    marca: Mapped[str] = mapped_column(default="")
    presentacion: Mapped[str] = mapped_column(default="")
    categoria: Mapped[str] = mapped_column(default="")
    imagen_url: Mapped[str | None]
    origen: Mapped[str]
    estado_validacion: Mapped[str] = mapped_column(default="pendiente")
    creado: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    actualizado: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Category(Base):
    __tablename__ = "categorias"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    empresa_id: Mapped[UUID | None] = mapped_column(ForeignKey(Company.id))
    nombre: Mapped[str]
    parent_id: Mapped[UUID | None] = mapped_column(ForeignKey("inpulso_core.categorias.id"))


class Barcode(Base):
    __tablename__ = "codigos_barras"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    empresa_id: Mapped[UUID | None] = mapped_column(ForeignKey(Company.id))
    producto_id: Mapped[UUID | None] = mapped_column(ForeignKey(StockProduct.id))
    catalogo_id: Mapped[UUID | None] = mapped_column(ForeignKey(MasterProduct.id))
    codigo: Mapped[str]
    tipo: Mapped[str]


class PriceHistory(Base):
    __tablename__ = "historial_precios"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    producto_id: Mapped[UUID] = mapped_column(ForeignKey(StockProduct.id))
    precio: Mapped[int]
    usuario_id: Mapped[UUID | None]
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CostHistory(Base):
    __tablename__ = "historial_costos"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    producto_id: Mapped[UUID] = mapped_column(ForeignKey(StockProduct.id))
    costo: Mapped[int]
    usuario_id: Mapped[UUID | None]
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Supplier(Base):
    __tablename__ = "proveedores"
    __table_args__ = (UniqueConstraint("empresa_id", "nombre"),)
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    empresa_id: Mapped[UUID] = mapped_column(ForeignKey(Company.id))
    nombre: Mapped[str]
    rut: Mapped[str] = mapped_column(default="")
    contacto: Mapped[str] = mapped_column(default="")


class Purchase(Base):
    __tablename__ = "compras"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    empresa_id: Mapped[UUID] = mapped_column(ForeignKey(Company.id))
    sucursal_id: Mapped[UUID] = mapped_column(ForeignKey(Branch.id))
    proveedor_id: Mapped[UUID] = mapped_column(ForeignKey(Supplier.id))
    usuario_id: Mapped[UUID]
    estado: Mapped[str] = mapped_column(default="pendiente")
    creado: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    recibido: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PurchaseLine(Base):
    __tablename__ = "detalle_compras"
    compra_id: Mapped[UUID] = mapped_column(ForeignKey(Purchase.id), primary_key=True)
    producto_id: Mapped[UUID] = mapped_column(ForeignKey(StockProduct.id), primary_key=True)
    cantidad: Mapped[int]
    costo: Mapped[int]


class Transfer(Base):
    __tablename__ = "transferencias"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    empresa_id: Mapped[UUID] = mapped_column(ForeignKey(Company.id))
    origen_id: Mapped[UUID] = mapped_column(ForeignKey(Branch.id))
    destino_id: Mapped[UUID] = mapped_column(ForeignKey(Branch.id))
    producto_id: Mapped[UUID] = mapped_column(ForeignKey(StockProduct.id))
    cantidad: Mapped[int]
    usuario_id: Mapped[UUID]
    creado: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class IdempotentOperation(Base):
    __tablename__ = "operaciones_idempotentes"
    solicitud_id: Mapped[UUID] = mapped_column(primary_key=True)
    empresa_id: Mapped[UUID] = mapped_column(ForeignKey(Company.id))
    usuario_id: Mapped[UUID]
    tipo: Mapped[str]
    resumen: Mapped[str]
    respuesta: Mapped[dict] = mapped_column(JSON)
    creado: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
