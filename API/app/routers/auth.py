from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.constants import PRIMARY_ADMIN_EMAIL
from app.data.database import get_db
from app.data.schemas.auth import LoginRequest, Token
from app.models.colaborador import Colaborador
from app.rate_limit import authentication_rate_limiter
from app.security import create_access_token, verify_password


router = APIRouter(prefix="/api/auth", tags=["Autenticación"])


def _find_user(db: Session, email: str) -> Colaborador | None:
    return (
        db.query(Colaborador)
        .filter(func.lower(Colaborador.email) == email.strip().casefold())
        .first()
    )


def _validate_operational_login(
    request: Request,
    email: str,
    password: str,
    db: Session,
) -> Colaborador:
    scope = "inicio-sesion"
    authentication_rate_limiter.ensure_allowed(request, scope, email)
    user = _find_user(db, email)

    if not user or not verify_password(password, user.password):
        authentication_rate_limiter.register_failure(request, scope, email)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Correo o contraseña incorrectos",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if user.status != "activo":
        authentication_rate_limiter.register_failure(request, scope, email)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="El colaborador está inactivo en el sistema",
        )

    authentication_rate_limiter.reset(request, scope, email)
    return user


@router.post(
    "/login",
    response_model=Token,
    summary="Iniciar sesión en el panel web",
    description="Valida las credenciales del personal autorizado para usar el panel web.",
)
def login(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    user = _validate_operational_login(
        request,
        form_data.username,
        form_data.password,
        db,
    )
    access_token = create_access_token(data={"sub": user.email})
    return {"access_token": access_token, "token_type": "bearer"}


@router.post(
    "/login-json",
    summary="Iniciar sesión en la aplicación móvil",
    description="Devuelve el token y el perfil necesario para la aplicación móvil.",
)
def login_json(
    request: Request,
    credentials: LoginRequest,
    db: Session = Depends(get_db),
):
    user = _validate_operational_login(
        request,
        credentials.username,
        credentials.password,
        db,
    )
    access_token = create_access_token(data={"sub": user.email})
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "nombre": user.name,
            "email": user.email,
            "rol": user.role.lower(),
            "shift": user.shift,
            "photo": user.photo,
            "status": user.status,
        },
    }


@router.post(
    "/acceso-documentacion",
    response_model=Token,
    summary="Autorizar la documentación interactiva",
    description="Acceso exclusivo de la cuenta administradora principal a Swagger.",
)
def documentation_login(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    scope = "documentacion-api"
    email = form_data.username.strip().casefold()
    authentication_rate_limiter.ensure_allowed(request, scope, email)
    user = _find_user(db, email)

    if not user or not verify_password(form_data.password, user.password):
        authentication_rate_limiter.register_failure(request, scope, email)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Acceso no autorizado",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if (
        user.email.casefold() != PRIMARY_ADMIN_EMAIL
        or user.role != "ADMINISTRADOR"
        or user.status != "activo"
    ):
        authentication_rate_limiter.register_failure(request, scope, email)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acceso no autorizado: solo puede ingresar el administrador principal",
        )

    authentication_rate_limiter.reset(request, scope, email)
    access_token = create_access_token(data={"sub": user.email})
    return {"access_token": access_token, "token_type": "bearer"}
