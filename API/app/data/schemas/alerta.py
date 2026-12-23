from pydantic import BaseModel, ConfigDict
from datetime import datetime

class AlertaBase(BaseModel):
    title: str
    description: str

class AlertaCreate(AlertaBase):
    pass

class AlertaResponse(AlertaBase):
    id: int
    is_read: bool
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)
