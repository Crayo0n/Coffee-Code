from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

class MesaBase(BaseModel):
    number: int = Field(gt=0)
    status: Literal["available", "busy"] = "available"

class MesaCreate(MesaBase):
    pass

class MesaUpdateStatus(BaseModel):
    status: Literal["available", "busy"]

class MesaResponse(MesaBase):
    id: int
    model_config = ConfigDict(from_attributes=True)
