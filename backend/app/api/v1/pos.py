"""Fundamentos del POS: cajas y turnos. No procesa pagos."""
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.v1.core import allowed_branch, membership, record
from app.core.database import session
from app.core.model_v1 import Membership
from app.core.pos_models import CashMovement, CashRegister, CashShift
from app.core.security import Identity, identity

router = APIRouter(prefix='/api/v1/pos', tags=['POS'])


class RegisterForm(BaseModel):
    sucursal_id: UUID
    nombre: str = Field(min_length=1, max_length=100)
    asignado_id: UUID | None = None


class OpenForm(BaseModel):
    caja_id: UUID
    fondo_inicial: int = Field(ge=0, le=2_000_000_000)


class MoveForm(BaseModel):
    tipo: Literal['ingreso', 'retiro']
    monto: int = Field(gt=0, le=2_000_000_000)
    motivo: str = Field(min_length=1, max_length=200)


class CloseForm(BaseModel):
    efectivo_contado: int = Field(ge=0, le=2_000_000_000)


def manager(link: Membership):
    if link.rol not in ('propietario', 'encargado'):
        raise HTTPException(403, 'Se requiere permiso para administrar cajas')


def can_operate(link: Membership):
    if link.rol not in ('propietario', 'encargado', 'vendedor'):
        raise HTTPException(403, 'No tienes permiso para operar la caja')


def get_shift(shift_id: UUID, link: Membership, db: Session, lock=False):
    query = select(CashShift).where(CashShift.id == shift_id, CashShift.empresa_id == link.empresa_id)
    shift = db.scalar(query.with_for_update() if lock else query)
    if not shift:
        raise HTTPException(404, 'Turno no disponible')
    allowed_branch(shift.sucursal_id, link, db)
    return shift


def own_shift(shift: CashShift, link: Membership, user: Identity):
    if link.rol == 'vendedor' and shift.usuario_id != user.id:
        raise HTTPException(403, 'Solo puedes operar tu propio turno')


@router.get('/cajas')
def registers(sucursal_id: UUID, link: Membership = Depends(membership), db: Session = Depends(session)):
    allowed_branch(sucursal_id, link, db)
    return [record(x) for x in db.scalars(select(CashRegister).where(
        CashRegister.empresa_id == link.empresa_id, CashRegister.sucursal_id == sucursal_id))]


@router.post('/cajas', status_code=201)
def create_register(data: RegisterForm, link: Membership = Depends(membership), db: Session = Depends(session)):
    manager(link)
    allowed_branch(data.sucursal_id, link, db)
    if data.asignado_id and not db.get(Membership, (data.asignado_id, link.empresa_id)):
        raise HTTPException(404, 'Usuario no disponible en esta empresa')
    item = CashRegister(empresa_id=link.empresa_id, **data.model_dump())
    db.add(item)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, 'Ya existe una caja con ese nombre')
    return record(item)


@router.post('/turnos/abrir', status_code=201)
def open_shift(data: OpenForm, link: Membership = Depends(membership), user: Identity = Depends(identity), db: Session = Depends(session)):
    can_operate(link)
    cash = db.scalar(select(CashRegister).where(CashRegister.id == data.caja_id,
        CashRegister.empresa_id == link.empresa_id).with_for_update())
    if not cash:
        raise HTTPException(404, 'Caja no disponible')
    allowed_branch(cash.sucursal_id, link, db)
    if not cash.activa:
        raise HTTPException(409, 'Caja desactivada')
    if link.rol == 'vendedor' and cash.asignado_id != user.id:
        raise HTTPException(403, 'La caja no está asignada a este vendedor')
    if db.scalar(select(CashShift.id).where(CashShift.caja_id == cash.id, CashShift.estado == 'abierto')):
        raise HTTPException(409, 'La caja ya tiene un turno abierto')
    shift = CashShift(empresa_id=link.empresa_id, sucursal_id=cash.sucursal_id, caja_id=cash.id,
                      usuario_id=user.id, fondo_inicial=data.fondo_inicial)
    db.add(shift)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, 'La caja ya tiene un turno abierto')
    return record(shift)


@router.get('/turnos/actual')
def active_shift(caja_id: UUID, link: Membership = Depends(membership), user: Identity = Depends(identity), db: Session = Depends(session)):
    cash = db.scalar(select(CashRegister).where(CashRegister.id == caja_id, CashRegister.empresa_id == link.empresa_id))
    if not cash:
        raise HTTPException(404, 'Caja no disponible')
    allowed_branch(cash.sucursal_id, link, db)
    shift = db.scalar(select(CashShift).where(CashShift.caja_id == cash.id, CashShift.estado == 'abierto'))
    if shift:
        own_shift(shift, link, user)
    return record(shift) if shift else None


@router.get('/turnos')
def shift_history(sucursal_id: UUID, link: Membership = Depends(membership), user: Identity = Depends(identity), db: Session = Depends(session)):
    allowed_branch(sucursal_id, link, db)
    query = select(CashShift).where(CashShift.empresa_id == link.empresa_id, CashShift.sucursal_id == sucursal_id)
    if link.rol == 'vendedor':
        query = query.where(CashShift.usuario_id == user.id)
    return [record(shift) for shift in db.scalars(query.order_by(CashShift.abierto.desc()).limit(100))]


@router.post('/turnos/{turno_id}/movimientos', status_code=201)
def cash_move(turno_id: UUID, data: MoveForm, link: Membership = Depends(membership), user: Identity = Depends(identity), db: Session = Depends(session)):
    manager(link)
    shift = get_shift(turno_id, link, db, lock=True)
    if shift.estado != 'abierto':
        raise HTTPException(409, 'El turno está cerrado')
    movement = CashMovement(turno_id=shift.id, usuario_id=user.id, **data.model_dump())
    db.add(movement)
    db.commit()
    return record(movement)


@router.get('/turnos/{turno_id}/resumen')
def shift_summary(turno_id: UUID, link: Membership = Depends(membership), user: Identity = Depends(identity), db: Session = Depends(session)):
    shift = get_shift(turno_id, link, db)
    own_shift(shift, link, user)
    moves = list(db.scalars(select(CashMovement).where(CashMovement.turno_id == shift.id)))
    expected = shift.fondo_inicial + sum(x.monto if x.tipo == 'ingreso' else -x.monto for x in moves)
    return {'turno': record(shift), 'movimientos': [record(x) for x in moves], 'efectivo_esperado': expected}


@router.post('/turnos/{turno_id}/cerrar')
def close_shift(turno_id: UUID, data: CloseForm, link: Membership = Depends(membership), user: Identity = Depends(identity), db: Session = Depends(session)):
    can_operate(link)
    shift = get_shift(turno_id, link, db, lock=True)
    own_shift(shift, link, user)
    if shift.estado != 'abierto':
        raise HTTPException(409, 'El turno ya está cerrado')
    moves = db.scalars(select(CashMovement).where(CashMovement.turno_id == shift.id))
    expected = shift.fondo_inicial + sum(x.monto if x.tipo == 'ingreso' else -x.monto for x in moves)
    shift.efectivo_esperado = expected
    shift.efectivo_contado = data.efectivo_contado
    shift.diferencia = data.efectivo_contado - expected
    shift.estado = 'cerrado'
    shift.cerrado = datetime.now(timezone.utc)
    db.commit()
    return record(shift)
