from pydantic import BaseModel, ConfigDict

class CategoriaBase(BaseModel):
    name: str

class CategoriaCreate(CategoriaBase):
    pass

class CategoriaResponse(CategoriaBase):
    id: int
    model_config = ConfigDict(from_attributes=True)
