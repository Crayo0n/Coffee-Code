from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field
from typing import List, Optional
from .mesa import MesaResponse
from .colaborador import ColaboradorResponse
from .detalle_pedido import DetallePedidoCreate, DetallePedidoResponse

class PedidoBase(BaseModel):
    table_id: int
    notes: Optional[str] = None

class PedidoCreate(PedidoBase):
    detalles: List[DetallePedidoCreate] = Field(min_length=1)

class PedidoUpdateStatus(BaseModel):
    status: str

class PedidoResponse(BaseModel):
    id: int
    table_id: int
    waiter_id: int
    status: str
    created_at: datetime
    notes: Optional[str] = None
    mesa: Optional[MesaResponse] = None
    waiter: Optional[ColaboradorResponse] = None
    detalles: List[DetallePedidoResponse] = []
    model_config = ConfigDict(from_attributes=True)
