from pydantic import BaseModel, ConfigDict

class EstadoProductoBase(BaseModel):
    name: str

class EstadoProductoResponse(EstadoProductoBase):
    id: int
    model_config = ConfigDict(from_attributes=True)
