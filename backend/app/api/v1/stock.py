from uuid import UUID
from datetime import datetime, timezone
import re
import threading
import time
import httpx
import csv
import io
import base64
import binascii
import zipfile
import hashlib
import json
import os
from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.api.v1.core import Form, allowed_branch, membership, record
from app.core.database import session
from app.core.model_v1 import Branch, Membership
from app.core.security import Identity, identity
from app.core.stock_models import Barcode, Category, CostHistory, IdempotentOperation, MasterProduct, PriceHistory, Purchase, PurchaseLine, StockBalance, StockMovement, StockProduct, Supplier, Transfer
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from app.services.go_upc import ProductPage

router = APIRouter(prefix="/api/v1")
lookup_lock = threading.Lock()
last_lookup = 0.0


class ProductForm(Form):
    codigo: str = Field(min_length=1, max_length=64)
    nombre: str = Field(min_length=1, max_length=200)
    categoria: str = ""
    marca: str = ""
    imagen_url: str | None = None
    ean: str = ""
    costo: int = Field(ge=0)
    precio: int = Field(gt=0)


class MovementForm(Form):
    producto_id: UUID
    sucursal_id: UUID
    cantidad: int
    motivo: str = Field(min_length=1, max_length=200)
    solicitud_id: UUID


class CountForm(Form):
    producto_id: UUID
    sucursal_id: UUID
    cantidad: int = Field(ge=0)
    motivo: str = Field(min_length=1, max_length=200)
    solicitud_id: UUID


class MinimumForm(Form):
    producto_id: UUID
    sucursal_id: UUID
    minimo: int = Field(ge=0)


class CategoryForm(Form):
    nombre: str = Field(min_length=1, max_length=120)
    parent_id: UUID | None = None


class MasterForm(Form):
    codigo: str = Field(min_length=1, max_length=64)
    nombre: str = Field(min_length=1, max_length=200)
    marca: str = ""
    presentacion: str = ""
    categoria: str = ""
    imagen_url: str | None = None
    origen: str = Field(min_length=1, max_length=100)
    estado_validacion: str = Field(pattern="^(pendiente|validado|rechazado)$")


class SupplierForm(Form):
    nombre: str = Field(min_length=1, max_length=200)
    rut: str = ""
    contacto: str = ""


class PurchaseItem(Form):
    producto_id: UUID
    cantidad: int = Field(gt=0)
    costo: int = Field(ge=0)


class PurchaseForm(Form):
    sucursal_id: UUID
    proveedor_id: UUID
    productos: list[PurchaseItem] = Field(min_length=1, max_length=200)


class TransferForm(Form):
    producto_id: UUID
    origen_id: UUID
    destino_id: UUID
    cantidad: int = Field(gt=0)
    solicitud_id: UUID


class ImportForm(Form):
    contenido: str = Field(min_length=1, max_length=1000000)


class PreviewForm(Form):
    formato: str = Field(pattern="^(csv|xlsx)$")
    contenido: str = Field(min_length=1, max_length=1400000)


def writable(link: Membership):
    if link.rol not in ("propietario", "encargado"):
        raise HTTPException(403, "No tienes permiso para modificar inventario")


def begin_operation(data, kind, link, user, db, context=None):
    if data.solicitud_id is None:
        return None, None
    content = data.model_dump(mode="json", exclude={"solicitud_id"})
    if context is not None:
        content = {"datos": content, "contexto": context}
    payload = json.dumps(content, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(payload.encode()).hexdigest()
    insert = postgres_insert if db.get_bind().dialect.name == "postgresql" else sqlite_insert
    stmt = insert(IdempotentOperation).values(solicitud_id=data.solicitud_id, empresa_id=link.empresa_id,
        usuario_id=user.id, tipo=kind, resumen=digest, respuesta={})
    created = db.execute(stmt.on_conflict_do_nothing(index_elements=["solicitud_id"])
                         .returning(IdempotentOperation.solicitud_id)).scalar_one_or_none() is not None
    row = db.get(IdempotentOperation, data.solicitud_id)
    if not created:
        if row.empresa_id != link.empresa_id or row.usuario_id != user.id or row.tipo != kind or row.resumen != digest:
            raise HTTPException(409, "Identificador de solicitud ya utilizado con otros datos")
        return row, row.respuesta
    if kind != "movimiento" and db.scalar(select(StockMovement.id).where(StockMovement.solicitud_id == data.solicitud_id)):
        raise HTTPException(409, "Identificador de solicitud ya utilizado con otros datos")
    return row, None


def platform_admin(user: Identity = Depends(identity)):
    admins = {value.strip() for value in os.getenv("INPULSO_ADMIN_IDS", "").split(",") if value.strip()}
    if str(user.id) not in admins:
        raise HTTPException(403, "Se requiere autorización de administrador INpulso")
    return user


@router.get("/catalogo/administracion")
def list_master(user: Identity = Depends(platform_admin), db: Session = Depends(session)):
    rows = db.execute(select(MasterProduct, Barcode.codigo).join(Barcode, Barcode.catalogo_id == MasterProduct.id)
                      .where(Barcode.empresa_id.is_(None)).order_by(MasterProduct.nombre).limit(500))
    return [dict(record(product), codigo=code) for product, code in rows]


@router.post("/catalogo/administracion", status_code=201)
def create_master(data: MasterForm, user: Identity = Depends(platform_admin), db: Session = Depends(session)):
    product = MasterProduct(**data.model_dump(exclude={"codigo"}))
    db.add(product)
    try:
        db.flush()
        db.add(Barcode(catalogo_id=product.id, codigo=data.codigo, tipo="global"))
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "El código ya existe en el catálogo maestro")
    return dict(record(product), codigo=data.codigo)


@router.patch("/catalogo/administracion/{product_id}")
def edit_master(product_id: UUID, data: MasterForm, user: Identity = Depends(platform_admin), db: Session = Depends(session)):
    product = db.get(MasterProduct, product_id)
    barcode = db.scalar(select(Barcode).where(Barcode.catalogo_id == product_id, Barcode.empresa_id.is_(None)))
    if not product or not barcode:
        raise HTTPException(404, "Producto maestro no disponible")
    for field, value in data.model_dump(exclude={"codigo"}).items():
        setattr(product, field, value)
    product.actualizado = datetime.now(timezone.utc)
    barcode.codigo = data.codigo
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "El código ya existe en el catálogo maestro")
    return dict(record(product), codigo=barcode.codigo)


@router.get("/categorias")
def categories(link: Membership = Depends(membership), db: Session = Depends(session)):
    rows = db.scalars(select(Category).where((Category.empresa_id == link.empresa_id) | Category.empresa_id.is_(None)).order_by(Category.nombre))
    return [record(row) for row in rows]


@router.post("/categorias", status_code=201)
def create_category(data: CategoryForm, link: Membership = Depends(membership), db: Session = Depends(session)):
    writable(link)
    if data.parent_id:
        parent = db.get(Category, data.parent_id)
        if not parent or parent.empresa_id not in (None, link.empresa_id):
            raise HTTPException(404, "Categoría superior no disponible")
    item = Category(empresa_id=link.empresa_id, **data.model_dump())
    db.add(item)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "La categoría ya existe")
    return record(item)


@router.get("/catalogo/buscar")
def lookup(codigo: str, link: Membership = Depends(membership), db: Session = Depends(session)):
    global last_lookup
    code = codigo.strip()
    if not code or len(code) > 64:
        raise HTTPException(422, "Ingresa un código válido")
    product = db.scalar(select(StockProduct).where(StockProduct.empresa_id == link.empresa_id,
                                                   StockProduct.codigo == code))
    if product:
        result = record(product)
        if link.rol == "vendedor":
            result.pop("costo", None)
        return {"origen": "empresa", "producto": result}
    master = db.scalar(select(MasterProduct).join(Barcode, Barcode.catalogo_id == MasterProduct.id)
                       .where(Barcode.codigo == code, Barcode.empresa_id.is_(None)))
    if master:
        return {"origen": "catalogo", "producto": dict(record(master), codigo=code)}
    if not re.fullmatch(r"[0-9]{8}|[0-9]{12,14}", code):
        return {"origen": "no_encontrado", "producto": None}
    with lookup_lock:
        delay = 0.6 - (time.monotonic() - last_lookup)
        if delay > 0:
            time.sleep(delay)
        last_lookup = time.monotonic()
        try:
            response = httpx.get("https://go-upc.com/search", params={"q": code},
                                 follow_redirects=False, timeout=8)
        except httpx.RequestError:
            raise HTTPException(503, "No se pudo consultar el catálogo externo")
    if response.status_code == 404:
        return {"origen": "no_encontrado", "producto": None}
    if not response.is_success:
        raise HTTPException(503, "Catálogo externo temporalmente no disponible")
    page = ProductPage()
    page.feed(response.text)
    item = page.product(code)
    return {"origen": "go_upc" if item else "no_encontrado", "producto": item}


@router.get("/productos")
def products(sucursal_id: UUID, link: Membership = Depends(membership), db: Session = Depends(session)):
    allowed_branch(sucursal_id, link, db)
    query = select(StockProduct, StockBalance.cantidad, StockBalance.minimo).outerjoin(
        StockBalance, (StockBalance.producto_id == StockProduct.id) & (StockBalance.sucursal_id == sucursal_id)
    ).where(StockProduct.empresa_id == link.empresa_id).order_by(StockProduct.nombre)
    result = [dict(record(p), stock=quantity or 0, minimo=minimum or 0) for p, quantity, minimum in db.execute(query)]
    if link.rol == "vendedor":
        for product in result:
            product.pop("costo", None)
    return result


@router.post("/productos", status_code=201)
def create_product(data: ProductForm, link: Membership = Depends(membership), user: Identity = Depends(identity), db: Session = Depends(session)):
    writable(link)
    product = StockProduct(empresa_id=link.empresa_id, **data.model_dump())
    db.add(product)
    try:
        db.flush()
        db.add(Barcode(empresa_id=link.empresa_id, producto_id=product.id, codigo=product.codigo, tipo="interno"))
        db.add(PriceHistory(producto_id=product.id, precio=product.precio, usuario_id=user.id))
        db.add(CostHistory(producto_id=product.id, costo=product.costo, usuario_id=user.id))
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "El código ya existe en esta empresa")
    return record(product)


@router.post("/importaciones/productos", status_code=201)
def import_products(data: ImportForm, link: Membership = Depends(membership),
                    user: Identity = Depends(identity), db: Session = Depends(session)):
    writable(link)
    reader = csv.DictReader(io.StringIO(data.contenido.lstrip("\ufeff")))
    if not reader.fieldnames or not {"codigo", "nombre", "costo", "precio"}.issubset(reader.fieldnames):
        raise HTTPException(422, "CSV requiere columnas codigo,nombre,costo,precio")
    rows = []
    codes = set()
    for number, row in enumerate(reader, start=2):
        if number > 1001:
            raise HTTPException(422, "Máximo 1000 productos por archivo")
        try:
            item = ProductForm(codigo=row["codigo"], nombre=row["nombre"],
                               categoria=row.get("categoria") or "", costo=int(row["costo"]), precio=int(row["precio"]))
        except (ValueError, TypeError):
            raise HTTPException(422, f"Fila {number}: revisa los datos y montos enteros")
        if item.codigo in codes:
            raise HTTPException(409, f"Fila {number}: código repetido en el archivo")
        codes.add(item.codigo)
        rows.append(item)
    if not rows:
        raise HTTPException(422, "El archivo no contiene productos")
    if db.scalar(select(StockProduct.id).where(StockProduct.empresa_id == link.empresa_id, StockProduct.codigo.in_(codes)).limit(1)):
        raise HTTPException(409, "Ya existe al menos un código del archivo")
    try:
        for item in rows:
            product = StockProduct(empresa_id=link.empresa_id, **item.model_dump())
            db.add(product)
            db.flush()
            db.add(Barcode(empresa_id=link.empresa_id, producto_id=product.id, codigo=product.codigo, tipo="interno"))
            db.add(PriceHistory(producto_id=product.id, precio=product.precio, usuario_id=user.id))
            db.add(CostHistory(producto_id=product.id, costo=product.costo, usuario_id=user.id))
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Un código ya fue registrado")
    return {"importados": len(rows)}


@router.post("/importaciones/productos/vista-previa")
def preview_products(data: PreviewForm, link: Membership = Depends(membership), db: Session = Depends(session)):
    writable(link)
    try:
        if data.formato == "csv":
            reader = csv.DictReader(io.StringIO(data.contenido.lstrip("\ufeff")))
            headers = reader.fieldnames or []
            records = list(reader)
        else:
            from openpyxl import load_workbook
            raw = base64.b64decode(data.contenido, validate=True)
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                if sum(item.file_size for item in archive.infolist()) > 10000000:
                    raise ValueError("Archivo descomprimido demasiado grande")
            book = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
            try:
                rows = book.active.iter_rows(values_only=True)
                headers = [str(x).strip() if x is not None else "" for x in next(rows)]
                records = []
                for row in rows:
                    records.append(dict(zip(headers, row)))
                    if len(records) > 1000:
                        break
            finally:
                book.close()
    except (ValueError, binascii.Error, zipfile.BadZipFile, StopIteration, KeyError):
        raise HTTPException(422, "No se pudo leer el archivo")
    if not {"codigo", "nombre", "costo", "precio"}.issubset(headers):
        raise HTTPException(422, "Se requieren las columnas codigo,nombre,costo,precio")
    if len(records) > 1000:
        raise HTTPException(422, "Máximo 1000 productos por archivo")
    existing = set(db.scalars(select(StockProduct.codigo).where(StockProduct.empresa_id == link.empresa_id)))
    seen = set()
    results = []
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=["codigo", "nombre", "categoria", "costo", "precio"])
    writer.writeheader()
    for number, row in enumerate(records, start=2):
        code = str(row.get("codigo") or "").strip()
        reason = ""
        if isinstance(row.get("codigo"), (int, float)):
            reason = "El código debe ser texto para conservar ceros iniciales"
        elif code in seen:
            reason = "Código repetido en el archivo"
        elif code in existing:
            reason = "Código ya registrado"
        else:
            try:
                item = ProductForm(codigo=code, nombre=str(row.get("nombre") or ""),
                                   categoria=str(row.get("categoria") or ""),
                                   costo=int(str(row.get("costo") if row.get("costo") is not None else "")),
                                   precio=int(str(row.get("precio") if row.get("precio") is not None else "")))
                writer.writerow({k: getattr(item, k) for k in writer.fieldnames})
            except (ValueError, TypeError):
                reason = "Revisa nombre, código y montos enteros"
        seen.add(code)
        results.append({"fila": number, "codigo": code, "nombre": str(row.get("nombre") or ""), "error": reason})
    return {"filas": results, "contenido_validado": output.getvalue()}


@router.patch("/productos/{producto_id}")
def edit_product(producto_id: UUID, data: ProductForm, link: Membership = Depends(membership),
                 user: Identity = Depends(identity), db: Session = Depends(session)):
    writable(link)
    product = db.scalar(select(StockProduct).where(StockProduct.id == producto_id,
                        StockProduct.empresa_id == link.empresa_id).with_for_update())
    if not product:
        raise HTTPException(404, "Producto no disponible")
    if data.codigo != product.codigo:
        raise HTTPException(422, "La edición del código aún no está disponible")
    if data.precio != product.precio:
        db.add(PriceHistory(producto_id=product.id, precio=data.precio, usuario_id=user.id))
    if data.costo != product.costo:
        db.add(CostHistory(producto_id=product.id, costo=data.costo, usuario_id=user.id))
    for field, value in data.model_dump().items():
        setattr(product, field, value)
    db.commit()
    return record(product)


@router.get("/productos/{producto_id}")
def product_detail(producto_id: UUID, link: Membership = Depends(membership), db: Session = Depends(session)):
    product = db.scalar(select(StockProduct).where(StockProduct.id == producto_id,
                        StockProduct.empresa_id == link.empresa_id))
    if not product:
        raise HTTPException(404, "Producto no disponible")
    result = record(product)
    if link.rol == "vendedor":
        result.pop("costo", None)
    return result


@router.get("/productos/{producto_id}/historial")
def history(producto_id: UUID, link: Membership = Depends(membership), db: Session = Depends(session)):
    if link.rol == "vendedor":
        raise HTTPException(403, "No tienes permiso para consultar costos")
    product = db.scalar(select(StockProduct).where(StockProduct.id == producto_id,
                        StockProduct.empresa_id == link.empresa_id))
    if not product:
        raise HTTPException(404, "Producto no disponible")
    return {"precios": [record(x) for x in db.scalars(select(PriceHistory).where(PriceHistory.producto_id == producto_id).order_by(PriceHistory.fecha.desc()))],
            "costos": [record(x) for x in db.scalars(select(CostHistory).where(CostHistory.producto_id == producto_id).order_by(CostHistory.fecha.desc()))]}


@router.post("/inventario/movimientos")
def move(data: MovementForm, link: Membership = Depends(membership), user: Identity = Depends(identity), db: Session = Depends(session)):
    writable(link)
    if not data.cantidad:
        raise HTTPException(422, "La cantidad debe ser distinta de cero")
    branch = allowed_branch(data.sucursal_id, link, db)
    operation, replay = begin_operation(data, "movimiento", link, user, db)
    if replay is not None:
        return {**replay, "duplicado": True}
    product = db.scalar(select(StockProduct).where(StockProduct.id == data.producto_id,
                        StockProduct.empresa_id == link.empresa_id).with_for_update())
    if not branch or branch.empresa_id != link.empresa_id or not product:
        raise HTTPException(404, "Producto o sucursal no disponible")
    if data.solicitud_id:
        previous = db.scalar(select(StockMovement).where(StockMovement.solicitud_id == data.solicitud_id))
        if previous:
            if (previous.producto_id != product.id or previous.sucursal_id != branch.id
                or previous.usuario_id != user.id or previous.cantidad != data.cantidad or previous.motivo != data.motivo):
                raise HTTPException(409, "Identificador de solicitud ya utilizado")
            result = {"movimiento_id": str(previous.id), "duplicado": True}
            if operation is not None:
                operation.respuesta = result
                db.commit()
            return result
    balance = db.get(StockBalance, (product.id, branch.id))
    if not balance:
        balance = StockBalance(producto_id=product.id, sucursal_id=branch.id, cantidad=0, minimo=0)
        db.add(balance)
    if balance.cantidad + data.cantidad < 0:
        raise HTTPException(409, "Stock insuficiente")
    balance.cantidad += data.cantidad
    movement = StockMovement(producto_id=product.id, sucursal_id=branch.id, usuario_id=user.id,
                             cantidad=data.cantidad, motivo=data.motivo, solicitud_id=data.solicitud_id)
    db.add(movement)
    try:
        db.flush()
        result = {"cantidad": balance.cantidad, "movimiento_id": str(movement.id), "duplicado": False}
        if operation is not None:
            operation.respuesta = result
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "No se pudo registrar el movimiento; revisa la solicitud")
    return result


@router.post("/inventario/minimo")
def minimum(data: MinimumForm, link: Membership = Depends(membership), db: Session = Depends(session)):
    writable(link)
    branch = allowed_branch(data.sucursal_id, link, db)
    product = db.scalar(select(StockProduct).where(StockProduct.id == data.producto_id,
                        StockProduct.empresa_id == link.empresa_id).with_for_update())
    if not branch or branch.empresa_id != link.empresa_id or not product:
        raise HTTPException(404, "Producto o sucursal no disponible")
    balance = db.get(StockBalance, (product.id, branch.id))
    if not balance:
        balance = StockBalance(producto_id=product.id, sucursal_id=branch.id, cantidad=0, minimo=0)
        db.add(balance)
    balance.minimo = data.minimo
    db.commit()
    return {"minimo": balance.minimo}


@router.post("/inventario/conteos")
def count(data: CountForm, link: Membership = Depends(membership),
          user: Identity = Depends(identity), db: Session = Depends(session)):
    writable(link)
    branch = allowed_branch(data.sucursal_id, link, db)
    operation, previous = begin_operation(data, "conteo", link, user, db)
    if previous is not None:
        return previous
    product = db.scalar(select(StockProduct).where(StockProduct.id == data.producto_id,
                        StockProduct.empresa_id == link.empresa_id).with_for_update())
    if not branch or branch.empresa_id != link.empresa_id or not product:
        raise HTTPException(404, "Producto o sucursal no disponible")
    balance = db.get(StockBalance, (product.id, branch.id))
    if not balance:
        balance = StockBalance(producto_id=product.id, sucursal_id=branch.id, cantidad=0, minimo=0)
        db.add(balance)
    difference = data.cantidad - balance.cantidad
    balance.cantidad = data.cantidad
    db.add(StockMovement(producto_id=product.id, sucursal_id=branch.id, usuario_id=user.id,
                         cantidad=difference, motivo="Conteo físico: " + data.motivo))
    result = {"cantidad": balance.cantidad, "ajuste": difference}
    if operation is not None:
        operation.respuesta = result
    db.commit()
    return result


@router.get("/inventario/movimientos")
def movements(sucursal_id: UUID, link: Membership = Depends(membership), db: Session = Depends(session)):
    allowed_branch(sucursal_id, link, db)
    query = select(StockMovement, StockProduct.nombre).join(StockProduct).where(
        StockMovement.sucursal_id == sucursal_id, StockProduct.empresa_id == link.empresa_id
    ).order_by(StockMovement.creado.desc()).limit(200)
    return [dict(record(movement), nombre=name) for movement, name in db.execute(query)]


@router.get("/proveedores")
def suppliers(link: Membership = Depends(membership), db: Session = Depends(session)):
    return [record(x) for x in db.scalars(select(Supplier).where(Supplier.empresa_id == link.empresa_id).order_by(Supplier.nombre))]


@router.post("/proveedores", status_code=201)
def create_supplier(data: SupplierForm, link: Membership = Depends(membership), db: Session = Depends(session)):
    writable(link)
    item = Supplier(empresa_id=link.empresa_id, **data.model_dump())
    db.add(item)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "El proveedor ya existe")
    return record(item)


@router.patch("/proveedores/{proveedor_id}")
def edit_supplier(proveedor_id: UUID, data: SupplierForm, link: Membership = Depends(membership),
                  db: Session = Depends(session)):
    writable(link)
    supplier = db.scalar(select(Supplier).where(Supplier.id == proveedor_id, Supplier.empresa_id == link.empresa_id))
    if not supplier:
        raise HTTPException(404, "Proveedor no disponible")
    for field, value in data.model_dump().items():
        setattr(supplier, field, value)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "El proveedor ya existe")
    return record(supplier)


@router.get("/compras")
def purchases(link: Membership = Depends(membership), db: Session = Depends(session)):
    rows = db.scalars(select(Purchase).where(Purchase.empresa_id == link.empresa_id).order_by(Purchase.creado.desc()))
    result = []
    for purchase in rows:
        try:
            allowed_branch(purchase.sucursal_id, link, db)
            result.append(record(purchase))
        except HTTPException:
            continue
    return result


@router.post("/compras", status_code=201)
def create_purchase(data: PurchaseForm, link: Membership = Depends(membership),
                    user: Identity = Depends(identity), db: Session = Depends(session)):
    writable(link)
    branch = allowed_branch(data.sucursal_id, link, db)
    supplier = db.get(Supplier, data.proveedor_id)
    if not branch or branch.empresa_id != link.empresa_id or not supplier or supplier.empresa_id != link.empresa_id:
        raise HTTPException(404, "Sucursal o proveedor no disponible")
    ids = [line.producto_id for line in data.productos]
    if len(set(ids)) != len(ids):
        raise HTTPException(422, "Producto repetido en la compra")
    count = len(list(db.scalars(select(StockProduct.id).where(StockProduct.empresa_id == link.empresa_id, StockProduct.id.in_(ids)))))
    if count != len(ids):
        raise HTTPException(404, "Producto no disponible")
    purchase = Purchase(empresa_id=link.empresa_id, sucursal_id=branch.id, proveedor_id=supplier.id,
                        usuario_id=user.id, estado="pendiente")
    db.add(purchase)
    db.flush()
    db.add_all([PurchaseLine(compra_id=purchase.id, **item.model_dump()) for item in data.productos])
    db.commit()
    return record(purchase)


@router.post("/compras/{compra_id}/recibir")
def receive_purchase(compra_id: UUID, link: Membership = Depends(membership),
                     user: Identity = Depends(identity), db: Session = Depends(session)):
    writable(link)
    purchase = db.scalar(select(Purchase).where(Purchase.id == compra_id,
                         Purchase.empresa_id == link.empresa_id).with_for_update())
    if not purchase:
        raise HTTPException(404, "Compra no disponible")
    allowed_branch(purchase.sucursal_id, link, db)
    if purchase.estado == "recibida":
        return record(purchase)
    lines = list(db.scalars(select(PurchaseLine).where(PurchaseLine.compra_id == compra_id).order_by(PurchaseLine.producto_id)))
    for line in lines:
        product = db.scalar(select(StockProduct).where(StockProduct.id == line.producto_id,
                            StockProduct.empresa_id == link.empresa_id).with_for_update())
        if not product:
            raise HTTPException(409, "Producto no disponible")
        balance = db.get(StockBalance, (product.id, purchase.sucursal_id))
        if not balance:
            balance = StockBalance(producto_id=product.id, sucursal_id=purchase.sucursal_id, cantidad=0, minimo=0)
            db.add(balance)
        balance.cantidad += line.cantidad
        db.add(StockMovement(producto_id=product.id, sucursal_id=purchase.sucursal_id,
                             usuario_id=user.id, cantidad=line.cantidad, motivo="Recepción de compra"))
        if product.costo != line.costo:
            product.costo = line.costo
            db.add(CostHistory(producto_id=product.id, costo=line.costo, usuario_id=user.id))
    purchase.estado = "recibida"
    purchase.recibido = datetime.now(timezone.utc)
    db.commit()
    return record(purchase)


@router.post("/inventario/transferencias", status_code=201)
def transfer(data: TransferForm, link: Membership = Depends(membership),
             user: Identity = Depends(identity), db: Session = Depends(session)):
    writable(link)
    if data.origen_id == data.destino_id:
        raise HTTPException(422, "Selecciona sucursales diferentes")
    branches = [allowed_branch(data.origen_id, link, db), allowed_branch(data.destino_id, link, db)]
    operation, previous = begin_operation(data, "transferencia", link, user, db)
    if previous is not None:
        return previous
    product = db.scalar(select(StockProduct).where(StockProduct.id == data.producto_id,
                        StockProduct.empresa_id == link.empresa_id).with_for_update())
    if len(branches) != 2 or not product:
        raise HTTPException(404, "Producto o sucursal no disponible")
    origin = db.get(StockBalance, (product.id, data.origen_id))
    if not origin or origin.cantidad < data.cantidad:
        raise HTTPException(409, "Stock insuficiente")
    destination = db.get(StockBalance, (product.id, data.destino_id))
    if not destination:
        destination = StockBalance(producto_id=product.id, sucursal_id=data.destino_id, cantidad=0, minimo=0)
        db.add(destination)
    origin.cantidad -= data.cantidad
    destination.cantidad += data.cantidad
    item = Transfer(empresa_id=link.empresa_id, usuario_id=user.id, **data.model_dump(exclude={"solicitud_id"}))
    db.add(item)
    for branch_id, amount in ((data.origen_id, -data.cantidad), (data.destino_id, data.cantidad)):
        db.add(StockMovement(producto_id=product.id, sucursal_id=branch_id, usuario_id=user.id,
                             cantidad=amount, motivo="Transferencia entre sucursales"))
    db.flush()
    result = {"id": str(item.id), "empresa_id": str(item.empresa_id), "origen_id": str(item.origen_id),
              "destino_id": str(item.destino_id), "producto_id": str(item.producto_id),
              "cantidad": item.cantidad, "usuario_id": str(item.usuario_id), "creado": item.creado.isoformat()}
    if operation is not None:
        operation.respuesta = result
    db.commit()
    return result
