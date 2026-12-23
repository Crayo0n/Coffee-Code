from pydantic import BaseModel, ConfigDict, Field
from decimal import Decimal
from typing import Optional
from .categoria import CategoriaResponse
from .estado_producto import EstadoProductoResponse

class ProductoBase(BaseModel):
    name: str
    price: Decimal = Field(gt=0)
    category_id: int
    status_id: int
    stock: int = Field(default=50, ge=0)
    photo: Optional[str] = Field(
        default=None,
        description="Imagen JPG, PNG, WebP o GIF como URL o Data URL base64 (máximo 4 MB).",
        examples=["data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw=="],
    )
    description: Optional[str] = None

class ProductoCreate(ProductoBase):
    pass

class ProductoUpdate(BaseModel):
    name: Optional[str] = None
    price: Optional[Decimal] = Field(default=None, gt=0)
    category_id: Optional[int] = None
    status_id: Optional[int] = None
    stock: Optional[int] = Field(default=None, ge=0)
    photo: Optional[str] = Field(
        default=None,
        description="Nueva imagen JPG, PNG, WebP o GIF como URL o Data URL base64 (máximo 4 MB).",
    )
    description: Optional[str] = None

class ProductoResponse(ProductoBase):
    id: int
    categoria: Optional[CategoriaResponse] = None
    estado: Optional[EstadoProductoResponse] = None
    model_config = ConfigDict(from_attributes=True)
