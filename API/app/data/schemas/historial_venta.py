from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field
from decimal import Decimal
from datetime import date, time

class HistorialVentaBase(BaseModel):
    order_id: int
    payment_method: Literal["EFECTIVO", "TARJETA", "TRANSFERENCIA"]
    tips: Optional[Decimal] = Field(default=Decimal("0.00"), ge=0)

class HistorialVentaCreate(HistorialVentaBase):
    pass

class HistorialVentaResponse(BaseModel):
    ticket_id: int
    order_id: int
    date: date
    hour: time
    table_name: str
    subtotal: Decimal
    tips: Decimal
    total_paid: Decimal
    payment_method: str
    cashier_email: str
    model_config = ConfigDict(from_attributes=True)
