import re
import time
from contextlib import asynccontextmanager
from datetime import timedelta
from html import escape
from pathlib import Path

from fastapi import Depends, FastAPI, Form, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_redoc_html, get_swagger_ui_html
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from jose import JWTError, jwt
from sqlalchemy import func, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session
from .constants import PRIMARY_ADMIN_EMAIL
from .data.config import settings
from .data.database import engine, Base
from .data.database import get_db
from .models.colaborador import Colaborador
from .rate_limit import authentication_rate_limiter
from .routers import auth, colaboradores, productos, mesas, pedidos, ventas, alertas, estadisticas
from .security import create_access_token, verify_password
from .data.seed import seed_database

ASSETS_DIR = Path(__file__).resolve().parent / "assets"
FAVICON_PATH = ASSETS_DIR / "logo.png"
DOCS_SESSION_COOKIE = "coffeecode_docs_session"
DOCS_SESSION_MINUTES = 30
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

OPENAPI_TAGS = [
    {"name": "Autenticación", "description": "Inicio de sesión y emisión segura de tokens."},
    {"name": "Colaboradores", "description": "Personal, roles, turnos y perfiles."},
    {"name": "Productos", "description": "Catálogo, categorías y disponibilidad."},
    {"name": "Mesas", "description": "Disponibilidad y operación del salón."},
    {"name": "Pedidos", "description": "Comandas y seguimiento de pedidos."},
    {"name": "Ventas", "description": "Cobros, tickets e historial de ventas."},
    {"name": "Alertas", "description": "Avisos operativos para cocina y servicio."},
    {"name": "Estadísticas", "description": "Indicadores y reportes del negocio."},
    {"name": "Sistema", "description": "Estado general del servicio."},
]

SWAGGER_TRANSLATION_SCRIPT = """
<script>
(() => {
  const translations = new Map([
    ['Available authorizations', 'Autorizaciones disponibles'],
    ['Authorize', 'Autorizar'],
    ['Close', 'Cerrar'],
    ['Flow: password', 'Flujo: contraseña'],
    ['Token URL:', 'URL del token:'],
    ['username:', 'correo electrónico:'],
    ['password:', 'contraseña:'],
    ['client_id:', 'identificador del cliente:'],
    ['client_secret:', 'secreto del cliente:'],
    ['Scopes:', 'Permisos:'],
    ['Select all', 'Seleccionar todos'],
    ['Unselect all', 'Quitar selección'],
    ['Try it out', 'Probar'],
    ['Execute', 'Ejecutar'],
    ['Clear', 'Limpiar'],
    ['Cancel', 'Cancelar'],
    ['Parameters', 'Parámetros'],
    ['Request body', 'Cuerpo de la solicitud'],
    ['Responses', 'Respuestas'],
    ['Server response', 'Respuesta del servidor'],
    ['Response body', 'Cuerpo de la respuesta'],
    ['Response headers', 'Encabezados de la respuesta'],
    ['Example Value', 'Valor de ejemplo'],
    ['Schema', 'Esquema'],
    ['Models', 'Modelos'],
    ['Description', 'Descripción'],
    ['Download', 'Descargar'],
    ['No parameters', 'Sin parámetros'],
  ]);

  const translateSwagger = () => {
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    let node;
    while ((node = walker.nextNode())) {
      const original = node.nodeValue.trim();
      if (translations.has(original)) {
        node.nodeValue = node.nodeValue.replace(original, translations.get(original));
      } else if (original.includes('(OAuth2, password)')) {
        node.nodeValue = node.nodeValue.replace('(OAuth2, password)', '(OAuth2, contraseña)');
      }
    }
    document.querySelectorAll('input[name="username"]').forEach(input => {
      input.placeholder = 'Correo del administrador principal';
      input.autocomplete = 'username';
    });
    document.querySelectorAll('input[name="password"]').forEach(input => {
      input.placeholder = 'Contraseña';
      input.autocomplete = 'current-password';
    });
  };

  new MutationObserver(translateSwagger).observe(document.body, {
    childList: true,
    subtree: true,
  });
  translateSwagger();

  if (!document.getElementById('docsLogoutForm')) {
    const form = document.createElement('form');
    form.id = 'docsLogoutForm';
    form.method = 'post';
    form.action = '/docs/cerrar-sesion';
    form.innerHTML = '<button type="submit">Cerrar sesión</button>';
    form.style.cssText = 'position:fixed;top:14px;right:18px;z-index:9999;transition:transform .28s ease,opacity .22s ease;will-change:transform,opacity';
    const button = form.querySelector('button');
    button.style.cssText = 'padding:9px 14px;color:#fff;background:#684733;border:0;border-radius:10px;font-weight:700;cursor:pointer;box-shadow:0 8px 20px rgba(53,39,40,.2)';
    document.body.appendChild(form);

    let lastScrollY = Math.max(window.scrollY, 0);
    let scrollFrame = null;
    window.addEventListener('scroll', () => {
      if (scrollFrame !== null) return;
      scrollFrame = window.requestAnimationFrame(() => {
        const currentScrollY = Math.max(window.scrollY, 0);
        if (currentScrollY > lastScrollY && currentScrollY > 48) {
          form.style.transform = 'translateY(-140%)';
          form.style.opacity = '0';
          form.style.pointerEvents = 'none';
        } else if (currentScrollY < lastScrollY || currentScrollY <= 48) {
          form.style.transform = 'translateY(0)';
          form.style.opacity = '1';
          form.style.pointerEvents = 'auto';
        }
        lastScrollY = currentScrollY;
        scrollFrame = null;
      });
    }, { passive: true });
  }
})();
</script>
"""

@asynccontextmanager
async def lifespan(_: FastAPI):
    last_error = None
    for attempt in range(1, 11):
        try:
            Base.metadata.create_all(bind=engine)
            if settings.AUTO_SEED:
                seed_database()
            last_error = None
            break
        except OperationalError as exc:
            last_error = exc
            print(f"Base de datos no disponible (intento {attempt}/10)")
            time.sleep(2)

    if last_error is not None:
        raise last_error

    yield

app = FastAPI(
    title="API de Coffee-Code",
    description="Servicios centralizados en español para el panel web y la aplicación móvil.",
    version="1.0.0",
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
    openapi_tags=OPENAPI_TAGS,
)

# Configurar middleware de CORS para permitir peticiones del Frontend Web y Móvil
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Incluir los enrutadores analíticos y operativos
app.include_router(auth.router)
app.include_router(colaboradores.router)
app.include_router(productos.router)
app.include_router(mesas.router)
app.include_router(pedidos.router)
app.include_router(ventas.router)
app.include_router(alertas.router)
app.include_router(estadisticas.router)

@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return FileResponse(FAVICON_PATH, media_type="image/png")


def docs_login_page(
    error: str = "",
    email: str = "",
    status_code: int = 200,
) -> HTMLResponse:
    error_html = (
        f'<div class="login-error" role="alert">{escape(error)}</div>'
        if error
        else ""
    )
    return HTMLResponse(
        f"""<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Acceso a la API · Coffee-Code</title>
  <link rel="icon" href="/favicon.ico">
  <style>
    * {{ box-sizing: border-box; }}
    body {{
      min-height: 100vh;
      display: grid;
      margin: 0;
      place-items: center;
      padding: 24px;
      color: #392e2a;
      font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      background: radial-gradient(circle at 50% 50%, #faf6f5 0%, #f5eeea 100%);
      overflow: hidden;
      position: relative;
    }}
    body::before,
    body::after {{
      position: absolute;
      z-index: 0;
      content: "";
      border-radius: 50%;
      filter: blur(120px);
      pointer-events: none;
    }}
    body::before {{
      top: -10%;
      right: -5%;
      width: 450px;
      height: 450px;
      background: rgba(144, 105, 74, .08);
    }}
    body::after {{
      bottom: -15%;
      left: -5%;
      width: 500px;
      height: 500px;
      background: rgba(211, 184, 149, .1);
    }}
    .login-shell {{
      position: relative;
      z-index: 1;
      width: min(100%, 380px);
    }}
    .login-card {{
      width: 100%;
      padding: 45px 35px 40px;
      background: #fff;
      border: 1px solid rgba(144, 105, 74, .08);
      border-radius: 32px;
      box-shadow: 0 20px 45px rgba(53, 39, 40, .08);
    }}
    .brand {{
      display: flex;
      align-items: center;
      flex-direction: column;
      margin-bottom: 25px;
      text-align: center;
    }}
    .brand img {{
      width: 72px;
      height: 72px;
      margin-bottom: 16px;
      padding: 8px;
      object-fit: contain;
      background: #fff;
      border: 1px solid rgba(144, 105, 74, .08);
      border-radius: 20px;
      box-shadow: 0 8px 24px rgba(144, 105, 74, .1);
    }}
    .brand h1 {{
      margin: 0 0 3px;
      color: #352728;
      font-size: 2.1rem;
      font-weight: 800;
      letter-spacing: -.5px;
    }}
    .brand strong {{
      color: #a59c99;
      font-size: .72rem;
      font-weight: 750;
      letter-spacing: 2px;
      text-transform: uppercase;
    }}
    .login-error {{
      margin-bottom: 16px;
      padding: 11px 13px;
      color: #8b3535;
      font-size: 12px;
      font-weight: 700;
      background: #fbeaea;
      border: 1px solid #edcaca;
      border-radius: 11px;
    }}
    label {{
      display: block;
      margin: 0 0 8px;
      color: #a19593;
      font-size: .72rem;
      font-weight: 750;
      letter-spacing: .8px;
      text-transform: uppercase;
    }}
    .field {{ margin-bottom: 22px; text-align: left; }}
    .input-shell {{ position: relative; }}
    input {{
      width: 100%;
      height: 48px;
      padding: 11px 44px;
      color: #352728;
      font: inherit;
      font-size: .95rem;
      font-weight: 550;
      background: #faf6f5;
      border: 1px solid rgba(144, 105, 74, .12);
      border-radius: 16px;
      outline: none;
      transition: .18s ease;
    }}
    input::placeholder {{ color: #bfaea9; }}
    input:focus {{ background: #fff; border-color: #90694a; box-shadow: 0 0 0 4px rgba(144,105,74,.1); }}
    .field-error {{
      display: none;
      margin: 7px 3px 0;
      color: #c23d3a;
      font-size: 12px;
      font-weight: 750;
      line-height: 1.35;
    }}
    .field.has-error .field-error {{ display: block; }}
    .field.has-error input {{ color: #9f302f; background: #fff8f7; border-color: #d9534f; box-shadow: 0 0 0 4px rgba(217,83,79,.1); }}
    .field-icon {{
      position: absolute;
      top: 50%;
      left: 16px;
      width: 18px;
      height: 18px;
      color: #bfaea9;
      pointer-events: none;
      transform: translateY(-50%);
    }}
    .password-shell input {{ padding-right: 48px; }}
    .password-toggle {{
      position: absolute;
      top: 50%;
      right: 7px;
      display: grid;
      width: 35px;
      height: 35px;
      padding: 0;
      place-items: center;
      color: #8b7468;
      background: transparent;
      border: 0;
      border-radius: 10px;
      cursor: pointer;
      transform: translateY(-50%);
    }}
    .password-toggle:hover,
    .password-toggle[aria-pressed="true"] {{ color: #654530; background: #f1e7df; }}
    .password-toggle svg {{ width: 19px; height: 19px; }}
    .password-toggle .eye-closed {{ display: none; }}
    .password-toggle[aria-pressed="true"] .eye-open {{ display: none; }}
    .password-toggle[aria-pressed="true"] .eye-closed {{ display: block; }}
    .password-toggle:focus-visible {{ outline: 3px solid rgba(144,105,74,.17); outline-offset: 1px; }}
    .submit {{
      width: 100%;
      min-height: 48px;
      color: #fff;
      font-size: 13px;
      font-weight: 850;
      background: linear-gradient(135deg, #90694a, #654530);
      border: 0;
      border-radius: 16px;
      cursor: pointer;
      box-shadow: 0 10px 24px rgba(101,69,48,.22);
    }}
    .submit:hover {{ filter: brightness(1.06); transform: translateY(-1px); }}
    @media (max-width: 480px) {{
      body {{ padding: 12px; }}
      .login-card {{ padding: 25px 21px; }}
    }}
  </style>
</head>
<body>
  <main class="login-shell">
    <section class="login-card">
      <div class="brand">
        <img src="/favicon.ico" alt="Coffee-Code">
        <h1>Bienvenido</h1>
        <strong>API Coffee-Code</strong>
      </div>
      {error_html}
      <form id="docsLoginForm" method="post" action="/docs/login" novalidate>
        <div class="field" id="emailField">
          <label for="email">Correo electrónico</label>
          <div class="input-shell">
            <svg class="field-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" aria-hidden="true"><path d="M16 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0ZM5 21a7 7 0 0 1 14 0" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>
            <input id="email" name="email" type="email" value="{escape(email)}" placeholder="mau@coffeecode.com" autocomplete="username" required autofocus>
          </div>
          <p class="field-error" id="emailError" role="alert" aria-live="polite"></p>
        </div>
        <div class="field" id="passwordField">
          <label for="password">Contraseña</label>
          <div class="input-shell password-shell">
            <svg class="field-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" aria-hidden="true"><path d="M7 10V7a5 5 0 0 1 10 0v3M6 10h12a2 2 0 0 1 2 2v8H4v-8a2 2 0 0 1 2-2Z" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>
            <input id="password" name="password" type="password" placeholder="••••••" autocomplete="current-password" required>
            <button class="password-toggle" type="button" onclick="togglePassword(this)" aria-label="Mostrar contraseña" aria-pressed="false">
              <svg class="eye-open" viewBox="0 0 24 24" fill="none" stroke="currentColor" aria-hidden="true"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><circle cx="12" cy="12" r="3" stroke-width="2"/></svg>
              <svg class="eye-closed" viewBox="0 0 24 24" fill="none" stroke="currentColor" aria-hidden="true"><path d="M3 3l18 18M10.6 10.7a2 2 0 0 0 2.7 2.7M9.9 5.2A10.9 10.9 0 0 1 12 5c6.5 0 10 7 10 7a18.7 18.7 0 0 1-2.2 3.2M6.2 6.2C3.4 8.1 2 12 2 12s3.5 7 10 7c1.2 0 2.3-.2 3.3-.6" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>
            </button>
          </div>
          <p class="field-error" id="passwordError" role="alert" aria-live="polite"></p>
        </div>
        <button class="submit" type="submit">Ingresar a la API</button>
      </form>
    </section>
  </main>
  <script>
    function togglePassword(button) {{
      const input = document.getElementById('password');
      const show = input.type === 'password';
      input.type = show ? 'text' : 'password';
      button.setAttribute('aria-pressed', String(show));
      button.setAttribute('aria-label', show ? 'Ocultar contraseña' : 'Mostrar contraseña');
      input.focus();
    }}

    const form = document.getElementById('docsLoginForm');
    const emailInput = document.getElementById('email');
    const passwordInput = document.getElementById('password');

    function setFieldError(input, message) {{
      const field = input.closest('.field');
      const errorElement = field.querySelector('.field-error');
      field.classList.toggle('has-error', Boolean(message));
      input.setAttribute('aria-invalid', String(Boolean(message)));
      input.setAttribute('aria-describedby', errorElement.id);
      errorElement.textContent = message;
      return !message;
    }}

    function validateEmail() {{
      const value = emailInput.value.trim();
      if (!value) return setFieldError(emailInput, 'Escribe tu correo electrónico.');
      if (!emailInput.validity.valid) return setFieldError(emailInput, 'Escribe un correo electrónico válido.');
      return setFieldError(emailInput, '');
    }}

    function validatePassword() {{
      return setFieldError(
        passwordInput,
        passwordInput.value ? '' : 'Escribe la contraseña para continuar.'
      );
    }}

    emailInput.addEventListener('blur', validateEmail);
    emailInput.addEventListener('input', () => {{
      if (emailInput.closest('.field').classList.contains('has-error')) validateEmail();
    }});
    passwordInput.addEventListener('blur', validatePassword);
    passwordInput.addEventListener('input', () => {{
      if (passwordInput.closest('.field').classList.contains('has-error')) validatePassword();
    }});
    form.addEventListener('submit', event => {{
      const emailValid = validateEmail();
      const passwordValid = validatePassword();
      if (!emailValid || !passwordValid) {{
        event.preventDefault();
        (emailValid ? passwordInput : emailInput).focus();
      }}
    }});
  </script>
</body>
</html>""",
        status_code=status_code,
    )


def authenticate_docs_admin(
    request: Request,
    email: str,
    password: str,
    db: Session,
) -> Colaborador:
    normalized_email = email.strip().casefold()
    scope = "documentacion-personalizada"
    authentication_rate_limiter.ensure_allowed(request, scope, normalized_email)
    user = (
        db.query(Colaborador)
        .filter(func.lower(Colaborador.email) == normalized_email)
        .first()
    )
    if not user or not verify_password(password, user.password):
        authentication_rate_limiter.register_failure(request, scope, normalized_email)
        raise HTTPException(status_code=401, detail="Correo o contraseña incorrectos")
    if (
        user.email.casefold() != PRIMARY_ADMIN_EMAIL
        or user.role != "ADMINISTRADOR"
        or user.status != "activo"
    ):
        authentication_rate_limiter.register_failure(request, scope, normalized_email)
        raise HTTPException(
            status_code=403,
            detail="Acceso no autorizado: solo puede ingresar el administrador principal",
        )
    authentication_rate_limiter.reset(request, scope, normalized_email)
    return user


def get_docs_session_user(request: Request, db: Session) -> Colaborador | None:
    token = request.cookies.get(DOCS_SESSION_COOKIE)
    if not token:
        return None
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
    except JWTError:
        return None
    if payload.get("purpose") != "api-docs":
        return None
    email = str(payload.get("sub") or "").casefold()
    if email != PRIMARY_ADMIN_EMAIL:
        return None
    user = (
        db.query(Colaborador)
        .filter(func.lower(Colaborador.email) == email)
        .first()
    )
    if not user or user.role != "ADMINISTRADOR" or user.status != "activo":
        return None
    return user


def require_docs_session(
    request: Request,
    db: Session = Depends(get_db),
) -> Colaborador:
    user = get_docs_session_user(request, db)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="La sesión de documentación no existe o expiró",
        )
    return user


@app.get("/docs/login", include_in_schema=False)
def docs_login_form(request: Request, db: Session = Depends(get_db)):
    if get_docs_session_user(request, db):
        return RedirectResponse("/docs", status_code=303)
    return docs_login_page()


@app.post("/docs/login", include_in_schema=False)
def docs_login_submit(
    request: Request,
    email: str = Form(""),
    password: str = Form(""),
    db: Session = Depends(get_db),
):
    normalized_email = email.strip()
    if not normalized_email:
        return docs_login_page(
            "Escribe tu correo electrónico.",
            email=email,
            status_code=400,
        )
    if not EMAIL_PATTERN.fullmatch(normalized_email):
        return docs_login_page(
            "Escribe un correo electrónico válido.",
            email=email,
            status_code=400,
        )
    if not password:
        return docs_login_page(
            "Escribe la contraseña para continuar.",
            email=email,
            status_code=400,
        )
    try:
        user = authenticate_docs_admin(request, email, password, db)
    except HTTPException as exc:
        return docs_login_page(
            str(exc.detail),
            email=email,
            status_code=exc.status_code,
        )

    token = create_access_token(
        {
            "sub": user.email,
            "purpose": "api-docs",
        },
        expires_delta=timedelta(minutes=DOCS_SESSION_MINUTES),
    )
    response = RedirectResponse("/docs", status_code=303)
    response.set_cookie(
        DOCS_SESSION_COOKIE,
        token,
        max_age=DOCS_SESSION_MINUTES * 60,
        httponly=True,
        secure=request.url.scheme == "https",
        samesite="strict",
        path="/",
    )
    return response


@app.post("/docs/cerrar-sesion", include_in_schema=False)
def docs_logout():
    response = RedirectResponse("/docs/login", status_code=303)
    response.delete_cookie(DOCS_SESSION_COOKIE, path="/")
    return response


@app.get("/docs", include_in_schema=False)
def swagger_docs(request: Request, db: Session = Depends(get_db)):
    if not get_docs_session_user(request, db):
        return RedirectResponse("/docs/login", status_code=303)
    swagger_response = get_swagger_ui_html(
        openapi_url="/openapi.json",
        title=f"{app.title} - Documentación interactiva",
        swagger_favicon_url="/favicon.ico",
        swagger_ui_parameters={
            "displayRequestDuration": True,
            "docExpansion": "none",
            "filter": True,
            "persistAuthorization": False,
        },
    )
    html = swagger_response.body.decode("utf-8").replace(
        "</body>",
        f"{SWAGGER_TRANSLATION_SCRIPT}</body>",
    )
    return HTMLResponse(html)

@app.get("/redoc", include_in_schema=False)
def redoc_docs(request: Request, db: Session = Depends(get_db)):
    if not get_docs_session_user(request, db):
        return RedirectResponse("/docs/login", status_code=303)
    return get_redoc_html(
        openapi_url="/openapi.json",
        title=f"{app.title} - Referencia técnica",
        redoc_favicon_url="/favicon.ico",
    )


@app.get("/openapi.json", include_in_schema=False)
def protected_openapi(_: Colaborador = Depends(require_docs_session)):
    return JSONResponse(app.openapi())


@app.get("/")
def read_root():
    return {
        "estado": "en línea",
        "servicio": "API de Coffee-Code",
        "documentacion": "/docs (acceso protegido)",
    }

@app.get("/health", tags=["Sistema"])
def health_check(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"estado": "saludable", "base_de_datos": "conectada"}
