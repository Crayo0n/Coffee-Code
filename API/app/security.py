from datetime import datetime, timedelta
from typing import Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
import bcrypt
from sqlalchemy.orm import Session
from .data.config import settings
from .data.database import get_db
from . import models

# Flujo OAuth2 mostrado en la documentación interactiva. El endpoint indicado
# entrega tokens únicamente al administrador principal; los clientes normales
# conservan sus endpoints de inicio de sesión existentes.
oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/auth/acceso-documentacion",
    scheme_name="Acceso del administrador principal",
    description=(
        "Autorización exclusiva para consultar y probar la API desde Swagger. "
        "Usa el correo y la contraseña de la cuenta administradora principal."
    ),
)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            hashed_password.encode("utf-8")
        )
    except Exception:
        return False

def get_password_hash(password: str) -> str:
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm="HS256")
    return encoded_jwt

# Dependencia para obtener el usuario autenticado actual
def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> models.Colaborador:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="No se pudieron validar las credenciales de acceso",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
        email: str = payload.get("sub")
        if email is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    user = db.query(models.Colaborador).filter(models.Colaborador.email == email).first()
    if user is None:
        raise credentials_exception
    if user.status != "activo":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Este colaborador se encuentra inactivo en el sistema"
        )
    return user


def require_roles(*allowed_roles: str):
    normalized = {role.upper() for role in allowed_roles}

    def _checker(current_user: models.Colaborador = Depends(get_current_user)) -> models.Colaborador:
        if (current_user.role or "").upper() not in normalized:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Acceso no autorizado para tu rol actual",
            )
        return current_user

    return _checker
