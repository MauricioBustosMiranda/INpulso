"""Ventas internas: importes calculados en servidor, sin procesamiento de pagos."""
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.api.v1.core import allowed_branch, membership
from app.api.v1.pos import can_operate, get_shift, own_shift, manager
from app.api.v1.stock import begin_operation
from app.core.database import session
from app.core.model_v1 import Branch, Company, Membership
from app.core.pos_models import Sale, SaleLine, SalePayment, SaleRefund, SaleRefundLine, SalePromotion
from app.core.security import Identity, identity
from app.core.stock_models import StockBalance, StockMovement, StockProduct

router = APIRouter(prefix='/api/v1/pos', tags=['POS'])
# Los precios y pagos CLP se redondean al peso; los porcentajes pueden tener decimales.
PESO = Decimal('1')


def rounded(value):
    return value.quantize(PESO, rounding=ROUND_HALF_UP)


class Line(BaseModel):
    producto_id: UUID
    cantidad: int = Field(gt=0, le=100000)
    promocion: Literal['normal','2x1','3x2','precio'] = 'normal'
    promocion_id: UUID | None = None
    precio_promocional: Decimal | None = Field(default=None, ge=0, max_digits=16, decimal_places=2)
    descuento_tipo: Literal['ninguno','porcentaje','monto'] = 'ninguno'
    descuento: Decimal = Field(default=Decimal('0'), ge=0, max_digits=16, decimal_places=2)

    @model_validator(mode='after')
    def validate_discount(self):
        if self.promocion_id and (self.promocion != 'normal' or self.descuento_tipo != 'ninguno'):
            raise ValueError('Una promoción configurada no se combina con otra promoción o descuento por línea')
        if self.promocion != 'normal' and self.descuento_tipo != 'ninguno':
            raise ValueError('Una línea no puede combinar promoción y descuento individual')
        if self.promocion == 'precio' and self.precio_promocional is None:
            raise ValueError('Falta el precio promocional')
        if self.precio_promocional is not None and self.precio_promocional != self.precio_promocional.to_integral_value():
            raise ValueError('El precio promocional debe expresarse en pesos enteros')
        if self.promocion != 'precio' and self.precio_promocional is not None:
            raise ValueError('Precio promocional incompatible')
        if self.descuento_tipo == 'ninguno' and self.descuento:
            raise ValueError('Selecciona el tipo de descuento')
        if self.descuento_tipo == 'porcentaje' and self.descuento > 100:
            raise ValueError('El porcentaje no puede superar 100')
        if self.descuento_tipo == 'monto' and self.descuento != self.descuento.to_integral_value():
            raise ValueError('El descuento monetario debe expresarse en pesos enteros')
        return self


class Cart(BaseModel):
    sucursal_id: UUID
    productos: list[Line] = Field(min_length=1, max_length=200)
    descuento_tipo: Literal['ninguno','porcentaje','monto'] = 'ninguno'
    descuento: Decimal = Field(default=Decimal('0'), ge=0, max_digits=16, decimal_places=2)

    @model_validator(mode='after')
    def valid_cart(self):
        if len({line.producto_id for line in self.productos}) != len(self.productos):
            raise ValueError('No repitas un producto en el carrito')
        if self.descuento_tipo == 'ninguno' and self.descuento:
            raise ValueError('Selecciona el tipo de descuento general')
        if self.descuento_tipo == 'porcentaje' and self.descuento > 100:
            raise ValueError('El porcentaje no puede superar 100')
        if self.descuento_tipo == 'monto' and self.descuento != self.descuento.to_integral_value():
            raise ValueError('El descuento monetario debe expresarse en pesos enteros')
        return self


class Payment(BaseModel):
    medio: Literal['efectivo','debito','credito','transferencia','otro']
    monto: Decimal = Field(gt=0, max_digits=16, decimal_places=2)
    recibido: Decimal | None = Field(default=None, ge=0, max_digits=16, decimal_places=2)

    @model_validator(mode='after')
    def integer_pesos(self):
        if self.monto != self.monto.to_integral_value() or (self.recibido is not None and self.recibido != self.recibido.to_integral_value()):
            raise ValueError('Los pagos se registran en pesos enteros')
        return self


class SaleRequest(Cart):
    turno_id: UUID
    solicitud_id: UUID
    referencia_tributaria: str | None = Field(default=None, max_length=200)
    pagos: list[Payment] = Field(max_length=20)


class RefundLine(BaseModel):
    detalle_venta_id: UUID
    cantidad: int = Field(gt=0, le=100000)
    apto: bool


class RefundRequest(BaseModel):
    turno_id: UUID
    solicitud_id: UUID
    motivo: str = Field(min_length=1, max_length=200)
    medio: Literal['efectivo','debito','credito','transferencia','otro']
    productos: list[RefundLine] = Field(min_length=1, max_length=200)

    @model_validator(mode='after')
    def unique_lines(self):
        if len({x.detalle_venta_id for x in self.productos})!=len(self.productos):
            raise ValueError('No repitas una línea de la venta')
        return self


class CancelRequest(BaseModel):
    turno_id: UUID
    solicitud_id: UUID
    motivo: str = Field(min_length=1, max_length=200)
    medio: Literal['efectivo','debito','credito','transferencia','otro']
    apto: bool


class PromotionForm(BaseModel):
    producto_id: UUID
    nombre: str = Field(min_length=1,max_length=100)
    tipo: Literal['2x1','3x2','precio']
    precio: Decimal | None = Field(default=None,ge=0,max_digits=16,decimal_places=2)
    inicio: datetime | None = None
    fin: datetime | None = None
    activa: bool = True

    @model_validator(mode='after')
    def valid_promotion(self):
        if (self.tipo=='precio') != (self.precio is not None): raise ValueError('Revisa el precio promocional')
        if self.precio is not None and self.precio!=self.precio.to_integral_value(): raise ValueError('Usa pesos enteros')
        if any(value is not None and value.utcoffset() is None for value in (self.inicio,self.fin)):
            raise ValueError('La vigencia debe incluir zona horaria')
        if self.inicio and self.fin and self.inicio>self.fin: raise ValueError('La fecha final debe ser posterior al inicio')
        return self


def promotion_record(item: SalePromotion):
    return {'id':str(item.id),'producto_id':str(item.producto_id),'nombre':item.nombre,'tipo':item.tipo,
        'precio':str(item.precio) if item.precio is not None else None,
        'inicio':item.inicio.isoformat() if item.inicio else None,'fin':item.fin.isoformat() if item.fin else None,'activa':item.activa}


@router.get('/promociones')
def promotions(link: Membership=Depends(membership), db: Session=Depends(session)):
    return [promotion_record(p) for p in db.scalars(select(SalePromotion).where(SalePromotion.empresa_id==link.empresa_id).order_by(SalePromotion.nombre))]


def save_promotion(data: PromotionForm, link: Membership, db: Session, item: SalePromotion | None=None):
    manager(link)
    product=db.scalar(select(StockProduct).where(StockProduct.id==data.producto_id,StockProduct.empresa_id==link.empresa_id))
    if not product: raise HTTPException(404,'Producto no disponible')
    if data.precio is not None and data.precio>product.precio: raise HTTPException(422,'El precio promocional supera el precio del producto')
    if item is None:
        item=SalePromotion(empresa_id=link.empresa_id,**data.model_dump());db.add(item)
    else:
        for key,value in data.model_dump().items():setattr(item,key,value)
    db.commit()
    return promotion_record(item)


@router.post('/promociones',status_code=201)
def create_promotion(data: PromotionForm, link: Membership=Depends(membership), db: Session=Depends(session)):
    return save_promotion(data,link,db)


@router.patch('/promociones/{promotion_id}')
def update_promotion(promotion_id: UUID, data: PromotionForm, link: Membership=Depends(membership), db: Session=Depends(session)):
    manager(link)
    item=db.scalar(select(SalePromotion).where(SalePromotion.id==promotion_id,SalePromotion.empresa_id==link.empresa_id))
    if not item:raise HTTPException(404,'Promoción no disponible')
    return save_promotion(data,link,db,item)


def calculate(data: Cart, link: Membership, db: Session, lock=False):
    can_operate(link)
    allowed_branch(data.sucursal_id, link, db)
    discounted = data.descuento_tipo != 'ninguno' or any(x.promocion_id or x.promocion != 'normal' or x.descuento_tipo != 'ninguno' for x in data.productos)
    if discounted and link.rol not in ('propietario','encargado'):
        raise HTTPException(403, 'No tienes permiso para aplicar descuentos')
    ids = sorted((line.producto_id for line in data.productos), key=str)
    statement = select(StockProduct).where(StockProduct.empresa_id == link.empresa_id, StockProduct.id.in_(ids)).order_by(StockProduct.id)
    products = {p.id:p for p in db.scalars(statement.with_for_update() if lock else statement)}
    if len(products) != len(ids):
        raise HTTPException(404, 'Producto no disponible')
    lines=[]
    for line in data.productos:
        product=products[line.producto_id]
        balance=db.get(StockBalance,(product.id,data.sucursal_id))
        if not product.activo or not balance or balance.cantidad < line.cantidad:
            raise HTTPException(409, f'Stock insuficiente o producto inactivo: {product.nombre}')
        price=Decimal(product.precio)
        gross=price*line.cantidad
        promo=None; kind=line.promocion; promo_price=line.precio_promocional
        if line.promocion_id:
            promo_query=select(SalePromotion).where(SalePromotion.id==line.promocion_id,SalePromotion.empresa_id==link.empresa_id,SalePromotion.producto_id==product.id)
            promo=db.scalar(promo_query.with_for_update() if lock else promo_query)
            now=datetime.now(timezone.utc)
            def utc(value): return value.replace(tzinfo=timezone.utc) if value and value.tzinfo is None else value
            if not promo or not promo.activa or (promo.inicio and utc(promo.inicio)>now) or (promo.fin and utc(promo.fin)<now):
                raise HTTPException(409,'La promoción no está vigente')
            kind=promo.tipo;promo_price=promo.precio
        if kind == '2x1': discount=price*(line.cantidad//2)
        elif kind == '3x2': discount=price*(line.cantidad//3)
        elif kind == 'precio':
            if promo_price > price: raise HTTPException(422,'El precio promocional no puede superar el precio normal')
            discount=(price-promo_price)*line.cantidad
        elif line.descuento_tipo == 'porcentaje': discount=rounded(gross*line.descuento/100)
        elif line.descuento_tipo == 'monto': discount=line.descuento
        else: discount=Decimal('0')
        discount=rounded(discount)
        if discount > gross: raise HTTPException(422,'El descuento no puede superar el precio')
        lines.append({'product':product,'quantity':line.cantidad,'promotion':kind,
                      'promo_id':promo.id if promo else None,'promo_name':promo.nombre if promo else None,
                      'promo_price':promo_price,'discount_type':line.descuento_tipo,
                      'discount_value':line.descuento,'general_discount':Decimal('0'),
                      'gross':gross,'discount':discount,'total':gross-discount})
    subtotal=sum((x['gross'] for x in lines),Decimal('0'))
    if subtotal > Decimal('9000000000000000'): raise HTTPException(422,'El importe del carrito excede el máximo permitido')
    intermediate=sum((x['total'] for x in lines),Decimal('0'))
    extra=rounded(intermediate*data.descuento/100) if data.descuento_tipo=='porcentaje' else data.descuento if data.descuento_tipo=='monto' else Decimal('0')
    if extra > intermediate: raise HTTPException(422,'El descuento general supera el total')
    # Asignación proporcional por línea; el remanente de centavos se reparte sin superar cada importe.
    remaining=extra
    for index, row in enumerate(lines):
        allocation = min(row['total'], remaining) if index == len(lines)-1 else min(row['total'], remaining, rounded(extra*row['total']/intermediate) if intermediate else Decimal('0'))
        row['discount']+=allocation
        row['general_discount']+=allocation
        row['total']-=allocation
        remaining-=allocation
    if remaining:
        for row in lines:
            allocation=min(row['total'], remaining)
            row['discount']+=allocation; row['general_discount']+=allocation; row['total']-=allocation; remaining-=allocation
    total=intermediate-extra
    net=rounded(total/Decimal('1.19'))
    remaining_net=net
    for index,row in enumerate(lines):
        allocation=min(row['total'],remaining_net) if index==len(lines)-1 else min(row['total'],remaining_net,rounded(net*row['total']/total) if total else Decimal('0'))
        row['net']=allocation;row['tax']=row['total']-allocation;remaining_net-=allocation
        row['net_cost']=rounded(Decimal(row['product'].costo)*row['quantity']/Decimal('1.19'))
    if remaining_net:
        for row in lines:
            allocation=min(row['tax'],remaining_net);row['net']+=allocation;row['tax']-=allocation;remaining_net-=allocation
    return {'lines':lines,'subtotal':subtotal,'descuento':subtotal-total,'neto':net,'impuesto':total-net,'total':total}


def public_totals(result):
    return {k:str(result[k]) for k in ('subtotal','descuento','neto','impuesto','total')}


@router.post('/carrito/calcular')
def preview(data: Cart, link: Membership = Depends(membership), db: Session = Depends(session)):
    return public_totals(calculate(data,link,db))


@router.post('/ventas', status_code=201)
def confirm_sale(data: SaleRequest, link: Membership = Depends(membership), user: Identity = Depends(identity), db: Session = Depends(session)):
    can_operate(link)
    shift=get_shift(data.turno_id,link,db,lock=True)
    own_shift(shift,link,user)
    if shift.sucursal_id != data.sucursal_id: raise HTTPException(404,'Turno no disponible en esta sucursal')
    operation, previous=begin_operation(data,'venta',link,user,db)
    if previous is not None: return previous
    if shift.estado != 'abierto': raise HTTPException(409,'La caja está cerrada')
    result=calculate(data,link,db,lock=True)
    if sum((p.monto for p in data.pagos),Decimal('0')) != result['total']:
        raise HTTPException(422,'Los pagos deben coincidir exactamente con el total')
    for p in data.pagos:
        if p.medio == 'efectivo':
            if p.recibido is None or p.recibido < p.monto: raise HTTPException(422,'El efectivo recibido es insuficiente')
        elif p.recibido is not None: raise HTTPException(422,'El monto recibido solo se usa en efectivo')
    sale_id=uuid4()
    sale=Sale(id=sale_id,empresa_id=link.empresa_id,sucursal_id=shift.sucursal_id,caja_id=shift.caja_id,
        turno_id=shift.id,usuario_id=user.id,solicitud_id=data.solicitud_id,folio='POS-'+sale_id.hex[:16].upper(),
        subtotal=result['subtotal'],descuento=result['descuento'],descuento_tipo=data.descuento_tipo,descuento_valor=data.descuento,
        neto=result['neto'],impuesto=result['impuesto'],tasa_iva=Decimal('19'),referencia_tributaria=data.referencia_tributaria,
        total=result['total'],costo=sum((Decimal(row['product'].costo)*row['quantity'] for row in result['lines']),Decimal('0')),
        costo_neto=sum((row['net_cost'] for row in result['lines']),Decimal('0')),
        margen_bruto=result['neto']-sum((row['net_cost'] for row in result['lines']),Decimal('0')))
    db.add(sale); db.flush()
    for row in result['lines']:
        p=row['product']; balance=db.get(StockBalance,(p.id,shift.sucursal_id))
        balance.cantidad-=row['quantity']
        db.add(SaleLine(venta_id=sale_id,producto_id=p.id,nombre=p.nombre,codigo=p.codigo,cantidad=row['quantity'],
            precio_original=p.precio,costo_unitario=p.costo,promocion=row['promotion'],promocion_id=row['promo_id'],
            promocion_nombre=row['promo_name'],precio_promocional=row['promo_price'],
            descuento_tipo=row['discount_type'],descuento_valor=row['discount_value'],descuento_general=row['general_discount'],
            descuento=row['discount'],total=row['total'],neto=row['net'],impuesto=row['tax'],costo_neto=row['net_cost'],
            margen_bruto=row['net']-row['net_cost']))
        db.add(StockMovement(producto_id=p.id,sucursal_id=shift.sucursal_id,usuario_id=user.id,cantidad=-row['quantity'],motivo='Venta '+sale.folio))
    for p in data.pagos:
        received=p.recibido if p.medio=='efectivo' else p.monto
        db.add(SalePayment(venta_id=sale_id,medio=p.medio,monto=p.monto,recibido=received,vuelto=received-p.monto))
    response={'id':str(sale.id),'folio':sale.folio,**public_totals(result)}
    operation.respuesta=response
    db.commit()
    return response


def visible_sale(sale_id: UUID, link: Membership, user: Identity, db: Session):
    sale=db.scalar(select(Sale).where(Sale.id==sale_id,Sale.empresa_id==link.empresa_id))
    if not sale: raise HTTPException(404,'Venta no disponible')
    allowed_branch(sale.sucursal_id,link,db)
    if link.rol=='vendedor' and sale.usuario_id!=user.id: raise HTTPException(404,'Venta no disponible')
    return sale


def sale_record(sale: Sale, link: Membership):
    result={'id':str(sale.id),'folio':sale.folio,'fecha':sale.fecha.isoformat(),
            'sucursal_id':str(sale.sucursal_id),'usuario_id':str(sale.usuario_id),
            'estado':sale.estado,'subtotal':str(sale.subtotal),'descuento':str(sale.descuento),
            'neto':str(sale.neto),'impuesto':str(sale.impuesto),'total':str(sale.total),
            'referencia_tributaria':sale.referencia_tributaria}
    if link.rol!='vendedor':
        result['costo']=str(sale.costo);result['costo_neto']=str(sale.costo_neto);result['margen_bruto']=str(sale.margen_bruto)
    return result


@router.get('/ventas')
def sales_history(sucursal_id: UUID, folio: str='', desde: datetime | None=None, hasta: datetime | None=None,
                  vendedor_id: UUID | None=None, medio: str='', estado: str='', offset: int=0, limit: int=50,
                  link: Membership=Depends(membership), user: Identity=Depends(identity), db: Session=Depends(session)):
    allowed_branch(sucursal_id,link,db)
    if offset<0 or not 1<=limit<=100: raise HTTPException(422,'Paginación inválida')
    query=select(Sale).where(Sale.empresa_id==link.empresa_id,Sale.sucursal_id==sucursal_id)
    if link.rol=='vendedor': query=query.where(Sale.usuario_id==user.id)
    if folio: query=query.where(Sale.folio.ilike('%'+folio+'%'))
    if desde: query=query.where(Sale.fecha>=desde)
    if hasta: query=query.where(Sale.fecha<=hasta)
    if vendedor_id: query=query.where(Sale.usuario_id==vendedor_id)
    if estado: query=query.where(Sale.estado==estado)
    if medio: query=query.where(exists().where(SalePayment.venta_id==Sale.id,SalePayment.medio==medio))
    return [sale_record(item,link) for item in db.scalars(query.order_by(Sale.fecha.desc(),Sale.id).offset(offset).limit(limit))]


@router.get('/ventas/{venta_id}')
@router.get('/ventas/{venta_id}/comprobante')
def sale_detail(venta_id: UUID, link: Membership=Depends(membership), user: Identity=Depends(identity), db: Session=Depends(session)):
    sale=visible_sale(venta_id,link,user,db)
    lines=[]
    for line in db.scalars(select(SaleLine).where(SaleLine.venta_id==sale.id)):
        prior=list(db.scalars(select(SaleRefundLine).where(SaleRefundLine.detalle_venta_id==line.id)))
        row={'id':str(line.id),'producto_id':str(line.producto_id),'nombre':line.nombre,'codigo':line.codigo,'cantidad':line.cantidad,
             'devuelto':sum(x.cantidad for x in prior),'precio_original':str(line.precio_original),'promocion':line.promocion,
             'promocion_nombre':line.promocion_nombre,'descuento':str(line.descuento),'total':str(line.total)}
        row['neto']=str(line.neto);row['impuesto']=str(line.impuesto)
        if link.rol!='vendedor':
            row['costo_unitario']=str(line.costo_unitario);row['costo_neto']=str(line.costo_neto);row['margen_bruto']=str(line.margen_bruto)
        lines.append(row)
    payments=[{'medio':p.medio,'monto':str(p.monto),'recibido':str(p.recibido),'vuelto':str(p.vuelto)}
              for p in db.scalars(select(SalePayment).where(SalePayment.venta_id==sale.id))]
    company=db.get(Company,sale.empresa_id)
    branch=db.get(Branch,sale.sucursal_id)
    return {'empresa':company.nombre,'sucursal':branch.nombre,'venta':sale_record(sale,link),'productos':lines,'pagos':payments,
            'aviso':'Comprobante interno sin validez tributaria'}


def process_refund(venta_id: UUID, data, link: Membership, user: Identity, db: Session, cancel=False):
    manager(link)
    shift=get_shift(data.turno_id,link,db,lock=True)
    operation, previous=begin_operation(data,'anulacion' if cancel else 'devolucion',link,user,db,context={'venta_id':str(venta_id)})
    if previous is not None: return previous
    if shift.estado!='abierto': raise HTTPException(409,'La caja está cerrada')
    sale=db.scalar(select(Sale).where(Sale.id==venta_id,Sale.empresa_id==link.empresa_id).with_for_update())
    if not sale: raise HTTPException(404,'Venta no disponible')
    allowed_branch(sale.sucursal_id,link,db)
    if sale.sucursal_id!=shift.sucursal_id: raise HTTPException(404,'La venta pertenece a otra sucursal')
    if sale.estado not in ('confirmada','devuelta_parcial'): raise HTTPException(409,'La venta ya fue devuelta o anulada')
    lines=list(db.scalars(select(SaleLine).where(SaleLine.venta_id==sale.id)))
    existing=list(db.execute(select(SaleRefundLine).join(SaleRefund).where(SaleRefund.venta_id==sale.id)).scalars())
    if cancel and existing: raise HTTPException(409,'Una venta parcialmente devuelta no puede anularse; devuelve las unidades restantes')
    requests=[RefundLine(detalle_venta_id=x.id,cantidad=x.cantidad,apto=data.apto) for x in lines] if cancel else data.productos
    available={line.id:line for line in lines}
    if any(item.detalle_venta_id not in available for item in requests): raise HTTPException(404,'Detalle de venta no disponible')
    quantities={line.id:sum(x.cantidad for x in existing if x.detalle_venta_id==line.id) for line in lines}
    refunds={line.id:sum((x.importe for x in existing if x.detalle_venta_id==line.id),Decimal('0')) for line in lines}
    calculations=[]
    for item in requests:
        line=available[item.detalle_venta_id]
        updated=quantities[line.id]+item.cantidad
        if updated>line.cantidad: raise HTTPException(409,'La cantidad supera lo disponible para devolución')
        # Se calcula el total acumulado para que los redondeos parciales nunca excedan el importe original.
        value=rounded(Decimal(line.total)*updated/line.cantidad)-refunds[line.id]
        calculations.append((item,line,value))
    product_ids=sorted({line.producto_id for item,line,value in calculations if item.apto},key=str)
    if product_ids:
        list(db.scalars(select(StockProduct).where(StockProduct.empresa_id==link.empresa_id,StockProduct.id.in_(product_ids)).order_by(StockProduct.id).with_for_update()))
    refund=SaleRefund(empresa_id=link.empresa_id,venta_id=sale.id,turno_id=shift.id,usuario_id=user.id,
        solicitud_id=data.solicitud_id,motivo=data.motivo,medio=data.medio,total=sum((x[2] for x in calculations),Decimal('0')))
    db.add(refund);db.flush()
    for item,line,value in calculations:
        db.add(SaleRefundLine(devolucion_id=refund.id,detalle_venta_id=line.id,cantidad=item.cantidad,importe=value,apto=item.apto))
        quantities[line.id]+=item.cantidad
        if item.apto:
            balance=db.get(StockBalance,(line.producto_id,sale.sucursal_id))
            if not balance:
                balance=StockBalance(producto_id=line.producto_id,sucursal_id=sale.sucursal_id,cantidad=0,minimo=0);db.add(balance)
            balance.cantidad+=item.cantidad
            db.add(StockMovement(producto_id=line.producto_id,sucursal_id=sale.sucursal_id,usuario_id=user.id,
                cantidad=item.cantidad,motivo=('Anulación ' if cancel else 'Devolución ')+sale.folio))
    sale.estado='anulada' if cancel else 'devuelta' if all(quantities[x.id]==x.cantidad for x in lines) else 'devuelta_parcial'
    result={'id':str(refund.id),'venta_id':str(sale.id),'total':str(refund.total),'estado':sale.estado}
    operation.respuesta=result;db.commit()
    return result


@router.post('/ventas/{venta_id}/devoluciones',status_code=201)
def refund_sale(venta_id: UUID, data: RefundRequest, link: Membership=Depends(membership), user: Identity=Depends(identity), db: Session=Depends(session)):
    return process_refund(venta_id,data,link,user,db)


@router.post('/ventas/{venta_id}/anular',status_code=201)
def cancel_sale(venta_id: UUID, data: CancelRequest, link: Membership=Depends(membership), user: Identity=Depends(identity), db: Session=Depends(session)):
    return process_refund(venta_id,data,link,user,db,cancel=True)
