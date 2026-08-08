import base64
import binascii
import re
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.constants import PRIMARY_ADMIN_EMAIL
from app.data.database import get_db
from app.models.colaborador import Colaborador
from app.data.schemas.colaborador import ColaboradorCreate, ColaboradorUpdate, ColaboradorPasswordUpdate, ColaboradorResponse
from app.security import get_current_user, get_password_hash, verify_password

router = APIRouter(prefix="/api/colaboradores", tags=["Colaboradores"])

PROFILE_PHOTO_PATTERN = re.compile(r"^data:image/(?:png|jpeg|webp|gif);base64,([A-Za-z0-9+/=\r\n]+)$")
MAX_PROFILE_PHOTO_BYTES = 4 * 1024 * 1024


def require_administrator(user: Colaborador) -> None:
    if user.role != "ADMINISTRADOR":
        raise HTTPException(
            status_code=403,
            detail="Acceso no autorizado: se requiere el rol de administrador",
        )


def validate_profile_photo(photo: Optional[str]) -> None:
    """Valida la foto sin exigir credenciales de cambio de contraseña."""
    if photo is None:
        return
    if not isinstance(photo, str):
        raise HTTPException(status_code=400, detail="La foto de perfil no es válida")
    if photo.startswith(("http://", "https://")):
        if len(photo) > 2048:
            raise HTTPException(status_code=400, detail="La URL de la foto es demasiado larga")
        return
    match = PROFILE_PHOTO_PATTERN.fullmatch(photo)
    if not match:
        raise HTTPException(status_code=400, detail="Usa una imagen JPG, PNG, WebP o GIF válida")
    try:
        image_bytes = base64.b64decode(match.group(1), validate=True)
    except (binascii.Error, ValueError):
        raise HTTPException(status_code=400, detail="No se pudo procesar la foto de perfil")
    if len(image_bytes) > MAX_PROFILE_PHOTO_BYTES:
        raise HTTPException(status_code=400, detail="La foto o GIF no puede superar 4 MB")

@router.get(
    "",
    response_model=List[ColaboradorResponse],
    summary="Listar todos los usuarios",
    description="Devuelve todos los colaboradores registrados. Requiere una cuenta administradora.",
)
def get_colaboradores(
    role: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: Colaborador = Depends(get_current_user)
):
    require_administrator(current_user)
    query = db.query(Colaborador)
    if role:
        query = query.filter(Colaborador.role == role)
    return query.all()

@router.post("", response_model=ColaboradorResponse, status_code=status.HTTP_201_CREATED)
def create_colaborador(
    user_in: ColaboradorCreate,
    db: Session = Depends(get_db),
    current_user: Colaborador = Depends(get_current_user)
):
    require_administrator(current_user)
    # Validar si el email ya existe
    existing = db.query(Colaborador).filter(Colaborador.email == user_in.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Este correo electrónico ya está registrado")

    validate_profile_photo(user_in.photo)
    hashed_pwd = get_password_hash(user_in.password)
    new_user = Colaborador(
        name=user_in.name,
        email=user_in.email,
        role=user_in.role,
        shift=user_in.shift,
        password=hashed_pwd,
        photo=user_in.photo,
        status=user_in.status
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user

@router.get("/me/profile", response_model=ColaboradorResponse)
def get_my_profile(current_user: Colaborador = Depends(get_current_user)):
    return current_user

@router.put("/me/profile", response_model=ColaboradorResponse)
def update_my_profile(
    profile_in: ColaboradorUpdate,
    db: Session = Depends(get_db),
    current_user: Colaborador = Depends(get_current_user)
):
    if profile_in.name:
        current_user.name = profile_in.name
    supplied_fields = getattr(profile_in, "model_fields_set", getattr(profile_in, "__fields_set__", set()))
    if "photo" in supplied_fields:
        validate_profile_photo(profile_in.photo)
        current_user.photo = profile_in.photo

    db.commit()
    db.refresh(current_user)
    return current_user

@router.put("/me/password")
def change_my_password(
    passwords: ColaboradorPasswordUpdate,
    db: Session = Depends(get_db),
    current_user: Colaborador = Depends(get_current_user)
):
    if not verify_password(passwords.current_password, current_user.password):
        raise HTTPException(status_code=400, detail="La contraseña actual es incorrecta")
    if len(passwords.new_password) < 4:
        raise HTTPException(status_code=400, detail="La nueva contraseña debe tener al menos 4 caracteres")
        
    current_user.password = get_password_hash(passwords.new_password)
    db.commit()
    return {"message": "Contraseña actualizada con éxito"}

@router.put("/{id}", response_model=ColaboradorResponse)
def update_colaborador(
    id: int,
    user_in: ColaboradorUpdate,
    db: Session = Depends(get_db),
    current_user: Colaborador = Depends(get_current_user)
):
    require_administrator(current_user)
    user = db.query(Colaborador).filter(Colaborador.id == id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Colaborador no encontrado")

    supplied_fields = getattr(
        user_in,
        "model_fields_set",
        getattr(user_in, "__fields_set__", set()),
    )
    if user.email.casefold() == PRIMARY_ADMIN_EMAIL:
        if current_user.id != user.id:
            raise HTTPException(
                status_code=403,
                detail="Solo el administrador principal puede cambiar su propia contraseña",
            )
        protected_fields = supplied_fields - {"shift", "password", "password_confirmation"}
        if protected_fields:
            raise HTTPException(
                status_code=403,
                detail="La cuenta administradora principal está protegida; solo puede cambiar su turno o contraseña",
            )
        if user_in.password and user_in.password != user_in.password_confirmation:
            raise HTTPException(
                status_code=400,
                detail="La confirmación de la contraseña no coincide",
            )
        if user_in.password_confirmation and not user_in.password:
            raise HTTPException(
                status_code=400,
                detail="Escribe la nueva contraseña antes de confirmarla",
            )
    elif (
        user_in.password
        and user_in.password_confirmation is not None
        and user_in.password != user_in.password_confirmation
    ):
        raise HTTPException(
            status_code=400,
            detail="La confirmación de la contraseña no coincide",
        )

    if user_in.password and len(user_in.password) < 4:
        raise HTTPException(
            status_code=400,
            detail="La contraseña debe tener al menos 4 caracteres",
        )
        
    if user_in.email and user_in.email != user.email:
        existing = db.query(Colaborador).filter(Colaborador.email == user_in.email).first()
        if existing:
            raise HTTPException(status_code=400, detail="El correo electrónico ya está registrado por otro colaborador")
            
    if user_in.name:
        user.name = user_in.name
    if user_in.email:
        user.email = user_in.email
    if user_in.role:
        user.role = user_in.role
    if user_in.shift:
        user.shift = user_in.shift
    if user_in.status:
        user.status = user_in.status
    if user_in.photo is not None:
        validate_profile_photo(user_in.photo)
        user.photo = user_in.photo
    if user_in.password:
        user.password = get_password_hash(user_in.password)
        
    db.commit()
    db.refresh(user)
    return user

@router.delete("/{id}")
def delete_colaborador(
    id: int,
    db: Session = Depends(get_db),
    current_user: Colaborador = Depends(get_current_user)
):
    require_administrator(current_user)
    user = db.query(Colaborador).filter(Colaborador.id == id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Colaborador no encontrado")
    if user.email.casefold() == PRIMARY_ADMIN_EMAIL:
        raise HTTPException(status_code=403, detail="La cuenta administradora principal está protegida y no puede eliminarse")
    if user.id == current_user.id:
        raise HTTPException(status_code=400, detail="No puedes eliminar tu propio usuario")
        
    db.delete(user)
    db.commit()
    return {"message": f"Colaborador {user.name} eliminado con éxito"}
