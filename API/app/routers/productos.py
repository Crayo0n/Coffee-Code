import base64
import binascii
import re
from typing import List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session
from app.data.database import get_db
from app.models.categoria import Categoria
from app.models.estado_producto import EstadoProducto
from app.models.producto import Producto
from app.models.colaborador import Colaborador
from app.data.schemas.categoria import CategoriaCreate, CategoriaResponse
from app.data.schemas.estado_producto import EstadoProductoResponse
from app.data.schemas.producto import ProductoCreate, ProductoUpdate, ProductoResponse
from app.models.detalle_pedido import DetallePedido
from app.security import require_roles

router = APIRouter(tags=["Productos"])

PRODUCT_PHOTO_PATTERN = re.compile(r"^data:image/(?:png|jpeg|webp|gif);base64,([A-Za-z0-9+/=\r\n]+)$")
PRODUCT_IMAGE_CONTENT_TYPES = {"image/png", "image/jpeg", "image/webp", "image/gif"}
MAX_PRODUCT_PHOTO_BYTES = 4 * 1024 * 1024


def validate_product_photo(photo: Optional[str]) -> None:
    if photo is None:
        return
    if not isinstance(photo, str):
        raise HTTPException(status_code=400, detail="La imagen del producto no es válida")
    if photo.startswith(("http://", "https://")):
        if len(photo) > 2048:
            raise HTTPException(status_code=400, detail="La URL de la imagen es demasiado larga")
        return
    if ".." not in photo and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._ /-]{0,254}\.(?:png|jpe?g|webp|gif)", photo, re.IGNORECASE):
        return
    match = PRODUCT_PHOTO_PATTERN.fullmatch(photo)
    if not match:
        raise HTTPException(status_code=400, detail="Usa una imagen JPG, PNG, WebP o GIF válida")
    try:
        image_bytes = base64.b64decode(match.group(1), validate=True)
    except (binascii.Error, ValueError):
        raise HTTPException(status_code=400, detail="No se pudo procesar la imagen del producto")
    if len(image_bytes) > MAX_PRODUCT_PHOTO_BYTES:
        raise HTTPException(status_code=400, detail="La imagen o GIF no puede superar 4 MB")

# --- ENDPOINTS DE CATEGORÍAS ---
@router.get("/api/categorias", response_model=List[CategoriaResponse])
def get_categorias(db: Session = Depends(get_db)):
    return db.query(Categoria).all()

@router.post("/api/categorias", response_model=CategoriaResponse, status_code=status.HTTP_201_CREATED)
def create_categoria(
    cat_in: CategoriaCreate,
    db: Session = Depends(get_db),
    current_user: Colaborador = Depends(require_roles("ADMINISTRADOR"))
):
    existing = db.query(Categoria).filter(Categoria.name == cat_in.name).first()
    if existing:
        raise HTTPException(status_code=400, detail="Esta categoría ya existe")

    new_cat = Categoria(name=cat_in.name)
    db.add(new_cat)
    db.commit()
    db.refresh(new_cat)
    return new_cat

@router.delete("/api/categorias/{id}")
def delete_categoria(
    id: int,
    db: Session = Depends(get_db),
    current_user: Colaborador = Depends(require_roles("ADMINISTRADOR"))
):
    cat = db.query(Categoria).filter(Categoria.id == id).first()
    if not cat:
        raise HTTPException(status_code=404, detail="Categoría no encontrada")
    db.delete(cat)
    db.commit()
    return {"message": f"Categoría '{cat.name}' eliminada"}

# --- ENDPOINTS DE ESTADOS DE PRODUCTOS ---
@router.get("/api/estados-productos", response_model=List[EstadoProductoResponse])
def get_estados_productos(db: Session = Depends(get_db)):
    return db.query(EstadoProducto).all()

# --- ENDPOINTS DE PRODUCTOS ---
@router.get("/api/productos", response_model=List[ProductoResponse], summary="Listar productos")
def get_productos(
    category_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    query = db.query(Producto)
    if category_id:
        query = query.filter(Producto.category_id == category_id)
    return query.all()

@router.post(
    "/api/productos",
    response_model=ProductoResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Agregar producto",
    description="Crea un producto. La imagen puede ser JPG, PNG, WebP o GIF en formato Data URL base64.",
)
def create_producto(
    prod_in: ProductoCreate,
    db: Session = Depends(get_db),
    current_user: Colaborador = Depends(require_roles("ADMINISTRADOR"))
):
    existing = db.query(Producto).filter(Producto.name == prod_in.name).first()
    if existing:
        raise HTTPException(status_code=400, detail="Ya existe un producto con este nombre")

    validate_product_photo(prod_in.photo)

    cat = db.query(Categoria).filter(Categoria.id == prod_in.category_id).first()
    if not cat:
        raise HTTPException(status_code=400, detail="La categoría especificada no existe")

    est = db.query(EstadoProducto).filter(EstadoProducto.id == prod_in.status_id).first()
    if not est:
        raise HTTPException(status_code=400, detail="El estado especificado no existe")

    new_prod = Producto(
        name=prod_in.name,
        price=prod_in.price,
        category_id=prod_in.category_id,
        status_id=prod_in.status_id,
        stock=prod_in.stock,
        photo=prod_in.photo,
        description=prod_in.description,
    )
    db.add(new_prod)
    db.commit()
    db.refresh(new_prod)
    return new_prod

@router.put(
    "/api/productos/{id}",
    response_model=ProductoResponse,
    summary="Editar producto",
    description="Actualiza un producto y acepta imágenes JPG, PNG, WebP o GIF en formato Data URL base64.",
)
def update_producto(
    id: int,
    prod_in: ProductoUpdate,
    db: Session = Depends(get_db),
    current_user: Colaborador = Depends(require_roles("ADMINISTRADOR"))
):
    prod = db.query(Producto).filter(Producto.id == id).first()
    if not prod:
        raise HTTPException(status_code=404, detail="Producto no encontrado")

    if prod_in.name and prod_in.name != prod.name:
        existing = db.query(Producto).filter(Producto.name == prod_in.name).first()
        if existing:
            raise HTTPException(status_code=400, detail="Ya existe otro producto con este nombre")

    if prod_in.category_id:
        cat = db.query(Categoria).filter(Categoria.id == prod_in.category_id).first()
        if not cat:
            raise HTTPException(status_code=400, detail="La categoría especificada no existe")
        prod.category_id = prod_in.category_id

    if prod_in.status_id:
        est = db.query(EstadoProducto).filter(EstadoProducto.id == prod_in.status_id).first()
        if not est:
            raise HTTPException(status_code=400, detail="El estado especificado no existe")
        prod.status_id = prod_in.status_id

    if prod_in.name:
        prod.name = prod_in.name
    if prod_in.price is not None:
        prod.price = prod_in.price
    if prod_in.stock is not None:
        prod.stock = prod_in.stock
    if prod_in.photo is not None:
        validate_product_photo(prod_in.photo)
        prod.photo = prod_in.photo
    if prod_in.description is not None:
        prod.description = prod_in.description

    db.commit()
    db.refresh(prod)
    return prod


@router.put(
    "/api/productos/{id}/imagen",
    response_model=ProductoResponse,
    summary="Subir imagen o GIF de un producto",
    description="Permite seleccionar directamente un archivo JPG, PNG, WebP o GIF desde Swagger.",
)
async def upload_producto_imagen(
    id: int,
    archivo: UploadFile = File(..., description="Imagen JPG, PNG, WebP o GIF, máximo 4 MB"),
    db: Session = Depends(get_db),
    current_user: Colaborador = Depends(require_roles("ADMINISTRADOR")),
):
    prod = db.query(Producto).filter(Producto.id == id).first()
    if not prod:
        raise HTTPException(status_code=404, detail="Producto no encontrado")

    content_type = (archivo.content_type or "").lower()
    if content_type not in PRODUCT_IMAGE_CONTENT_TYPES:
        raise HTTPException(status_code=400, detail="Selecciona una imagen JPG, PNG, WebP o GIF válida")
    image_bytes = await archivo.read(MAX_PRODUCT_PHOTO_BYTES + 1)
    if len(image_bytes) > MAX_PRODUCT_PHOTO_BYTES:
        raise HTTPException(status_code=400, detail="La imagen o GIF no puede superar 4 MB")
    if not image_bytes:
        raise HTTPException(status_code=400, detail="El archivo de imagen está vacío")

    prod.photo = f"data:{content_type};base64,{base64.b64encode(image_bytes).decode('ascii')}"
    db.commit()
    db.refresh(prod)
    return prod

@router.delete("/api/productos/{id}")
def delete_producto(
    id: int,
    db: Session = Depends(get_db),
    current_user: Colaborador = Depends(require_roles("ADMINISTRADOR"))
):
    prod = db.query(Producto).filter(Producto.id == id).first()
    if not prod:
        raise HTTPException(status_code=404, detail="Producto no encontrado")

    if db.query(DetallePedido).filter(DetallePedido.product_id == id).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No se puede eliminar el producto porque tiene pedidos asociados",
        )

    db.delete(prod)
    db.commit()
    return {"message": f"Producto {prod.name} eliminado con éxito"}
