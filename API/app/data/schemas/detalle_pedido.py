from pydantic import BaseModel, ConfigDict, Field
from typing import Optional
from .producto import ProductoResponse

class DetallePedidoBase(BaseModel):
    product_id: int
    quantity: int = Field(gt=0)

class DetallePedidoCreate(DetallePedidoBase):
    pass

class DetallePedidoResponse(BaseModel):
    id: int
    product_id: int
    quantity: int
    status: str = "PENDIENTE"
    producto: Optional[ProductoResponse] = None
    model_config = ConfigDict(from_attributes=True)

class DetallePedidoUpdateQuantity(BaseModel):
    quantity: int = Field(gt=0)

class DetallePedidoUpdateStatus(BaseModel):
    status: str

