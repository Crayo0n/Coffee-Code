from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.data.database import get_db
from app.data.schemas.mesa import MesaCreate, MesaResponse, MesaUpdateStatus
from app.models.colaborador import Colaborador
from app.models.mesa import Mesa
from app.models.pedido import Pedido
from app.security import get_current_user, require_roles

router = APIRouter(prefix="/api/mesas", tags=["Mesas"])


@router.get("", response_model=List[MesaResponse])
def get_mesas(db: Session = Depends(get_db)):
    return db.query(Mesa).order_by(Mesa.number).all()


@router.post("", response_model=MesaResponse, status_code=status.HTTP_201_CREATED)
def create_mesa(
    mesa_in: MesaCreate,
    db: Session = Depends(get_db),
    current_user: Colaborador = Depends(require_roles("ADMINISTRADOR")),
):
    existing = db.query(Mesa).filter(Mesa.number == mesa_in.number).first()
    if existing:
        raise HTTPException(status_code=400, detail="El número de mesa ya está registrado")

    new_mesa = Mesa(number=mesa_in.number, status=mesa_in.status)
    db.add(new_mesa)
    db.commit()
    db.refresh(new_mesa)
    return new_mesa


@router.put("/{id}/status", response_model=MesaResponse)
def update_mesa_status(
    id: int,
    status_in: MesaUpdateStatus,
    db: Session = Depends(get_db),
    current_user: Colaborador = Depends(get_current_user),
):
    mesa = db.query(Mesa).filter(Mesa.id == id).first()
    if not mesa:
        raise HTTPException(status_code=404, detail="Mesa no encontrada")

    mesa.status = status_in.status
    db.commit()
    db.refresh(mesa)
    return mesa


@router.delete("/{id}", status_code=status.HTTP_200_OK)
def delete_mesa(
    id: int,
    db: Session = Depends(get_db),
    current_user: Colaborador = Depends(require_roles("ADMINISTRADOR")),
):
    mesa = db.query(Mesa).filter(Mesa.id == id).first()
    if not mesa:
        raise HTTPException(status_code=404, detail="Mesa no encontrada")

    has_orders = db.query(Pedido).filter(Pedido.table_id == id).first()
    if has_orders:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No se puede eliminar la mesa porque tiene pedidos asociados",
        )

    db.delete(mesa)
    db.commit()
    return {"message": "Mesa eliminada exitosamente"}
