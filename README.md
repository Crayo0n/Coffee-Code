# Coffee-Code

![CI](https://github.com/Crayo0n/Coffee-Code/actions/workflows/ci.yml/badge.svg)
![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-009688?logo=fastapi&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.0+-000000?logo=flask&logoColor=white)
![React Native](https://img.shields.io/badge/React_Native-Expo_57-61DAFB?logo=react&logoColor=black)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)

**Coffee-Code** es un sistema integral **POS (Punto de Venta) y gestión operativa para cafeterías** que conecta un **panel administrativo web con inteligencia de negocio (Flask)** y una **aplicación móvil nativa por roles (React Native / Expo)** sobre una API REST centralizada en **FastAPI + PostgreSQL 15**.

El sistema cubre el ciclo completo del negocio: toma de comandas en mesa, control atómico de inventario y stock, preparación y alertas de cocina, cobro multi-método con propinas y tickets PDF, y exportación de reportes financieros y operativos en **Excel y PDF**.

---

## Arquitectura del Sistema

```mermaid
flowchart TB
    subgraph Clients["Clientes"]
        AdminWeb["Navegador — Panel Administrador"]
        WaiterApp["App Móvil — Rol Mesero"]
        KitchenApp["App Móvil — Rol Cocina"]
        CashierApp["App Móvil — Rol Caja"]
    end

    subgraph Containers["Docker Compose (coffeecode_network)"]
        Flask["web-flask (Flask Admin BI) — :5000"]
        API["API (FastAPI + SQLAlchemy 2.0) — :8000"]
        PG["PostgreSQL 15 — :5433 (host) / :5432 (red)"]
    end

    AdminWeb -->|"HTTP + Sesión HttpOnly"| Flask
    Flask -->|"REST + Bearer JWT"| API
    WaiterApp -->|"REST + Bearer JWT (SecureStore)"| API
    KitchenApp -->|"REST + Bearer JWT (SecureStore)"| API
    CashierApp -->|"REST + Bearer JWT (SecureStore)"| API
    API -->|"SQLAlchemy + Transacciones ACID"| PG
```

## Flujo Operativo POS e Inventario

```mermaid
flowchart LR
    Mesero["Mesero — Abre comanda y ocupa mesa"] -->|Descuento atómico de stock| Cocina["Cocina — Prepara platillos y emite alertas"]
    Cocina -->|Marca pedido LISTO| Caja["Caja — Calcula subtotal, propina y cobra"]
    Caja -->|Libera mesa y registra venta| BI["Administrador BI — KPIs y reportes PDF/Excel"]
    Mesero -.->|Cancelación| StockRestore["Restauración de stock y liberación de mesa"]
```

---

## Matriz de Roles y Permisos (RBAC)

| Rol | Cliente principal | Capacidades autorizadas |
| :--- | :--- | :--- |
| **`ADMINISTRADOR`** | Web (Flask) + Docs | KPIs, reportes financieros, exportaciones PDF/Excel, gestión de colaboradores, catálogo de productos, categorías y mesas. Acceso exclusivo a Swagger (`/docs`). |
| **`MESERO`** | Móvil (Expo) | Consulta de catálogo/mesas, apertura de comandas por mesa, ajuste de ítems, seguimiento y lectura de alertas de cocina. |
| **`COCINA`** | Móvil (Expo) | Visualización de pedidos en cola, cambio de estado por platillo/pedido (`PREPARANDO`, `LISTO`) y creación de alertas operativas. |
| **`CAJA`** | Móvil (Expo) | Consulta de detalles de ticket, cobro (`EFECTIVO`, `TARJETA`, `TRANSFERENCIA`) con propinas, historial de ventas y tickets PDF. |

---

## Aspectos Destacados de Ingeniería y Seguridad

- **Autenticación JWT y RBAC granular (`require_roles`):** Cada módulo de mutación y los **18 endpoints de analítica/exportación** exigen token Bearer JWT válido y el rol operativo correspondiente (`ADMINISTRADOR`, `CAJA`, `COCINA`, `MESERO`).
- **Control de fuerza bruta:** Limitador de ventana deslizante (`FailedAuthenticationRateLimiter`) en memoria con respuesta HTTP `429` y cabecera `Retry-After` tras 5 intentos fallidos de inicio de sesión.
- **Portal de documentación protegido:** `/docs`, `/redoc` y `/openapi.json` están protegidos mediante sesión cookie `HttpOnly` + `SameSite=Strict` exclusiva para el administrador principal.
- **Integridad de stock y ventas:** Bloqueo pesimista (`with_for_update()`) al abrir y cobrar pedidos, validación de pedido único activo por mesa (`409`), restauración automática de stock al cancelar, bloqueo de cambios sobre pedidos `PAGADO`/`CANCELADO` y protección contra eliminación de mesas o productos con historial (`409`).
- **Reportes ejecutivos automatizados:** Generación dinámica de reportes financieros, KPIs, gráficas y tickets en **PDF (ReportLab)** y **Excel (OpenPyXL / Pandas)**.
- **Calidad continua:** Suite **Pytest** aislada en SQLite temporal, linting con **Ruff** y pipeline en **GitHub Actions**.

---

## Stack Tecnológico

| Capa | Tecnología | Uso |
| :--- | :--- | :--- |
| **Backend API** | FastAPI, SQLAlchemy 2.0, Pydantic v2, bcrypt, python-jose | API REST, RBAC, transacciones POS, auth JWT |
| **Base de Datos** | PostgreSQL 15 (Alpine) | Persistencia relacional con healthchecks |
| **Reportes BI** | ReportLab, OpenPyXL, Pandas, Pillow | Exportaciones dinámicas PDF y Excel con gráficas |
| **Web Admin** | Flask 3, Jinja2, Requests | Panel administrativo con cookies `HttpOnly` y proxy autenticado |
| **App Móvil** | React Native, Expo SDK 57, Axios, SecureStore | Navegación diferenciada por rol (`Mesero`, `Cocina`, `Caja`) |
| **DevOps & CI** | Docker Compose, Pytest, HTTPX, Ruff, GitHub Actions | Orquestación reproducible, pruebas y validación continua |

---

## Inicio Rápido (Docker Compose)

### 1. Clonar y configurar variables de entorno

```bash
git clone https://github.com/Crayo0n/Coffee-Code.git
cd Coffee-Code
cp API/.env.template API/.env
```

Edita `API/.env` y define contraseñas y secretos seguros (`POSTGRES_PASSWORD`, `SECRET_KEY`, `FLASK_SECRET_KEY`).

### 2. Levantar la plataforma

```bash
docker compose up --build -d
```

Al iniciar, la API crea las tablas y ejecuta el sembrado inicial (`seed_database()`) automáticamente de forma idempotente.

#### Servicios disponibles

| Servicio | URL local | Descripción |
| :--- | :--- | :--- |
| **Panel Admin Web (Flask)** | `http://localhost:5000` | Dashboard BI, inventario, mesas y personal |
| **API REST (FastAPI)** | `http://localhost:8000` | Endpoints `/api/*` y healthcheck `/health` |
| **Docs Protegidos (Swagger)** | `http://localhost:8000/docs` | Requiere cuenta administradora principal |
| **PostgreSQL 15** | `localhost:5433` | Base de datos (`5432` dentro de la red Docker) |

#### Cuentas de demostración (sembradas automáticamente)

| Rol | Correo | Contraseña |
| :--- | :--- | :--- |
| **Administrador** | `mau@coffeecode.com` | `123` |
| **Mesero** | `mau.mesero@coffeecode.com` | `123` |
| **Cocina** | `mau.cocina@coffeecode.com` | `123` |
| **Caja** | `mau.caja@coffeecode.com` | `123` |

*(También se siembra una cuenta inactiva `mau.caja2@coffeecode.com` para validar el bloqueo `403` de colaboradores dados de baja).*

---

## App Móvil (`MovilReact/`)

```bash
cd MovilReact
cp .env.example .env
# Ajusta EXPO_PUBLIC_API_URL a la IP LAN de tu equipo si usas un dispositivo físico
npm install
npm start
```

---

## Pruebas Automatizadas y Linting

Las pruebas corren sobre una base SQLite temporal aislada, sin requerir PostgreSQL ni Docker:

```bash
cd API
pip install -r requirements.txt -r requirements-dev.txt
ruff check app tests
pytest -v
```

### Escenarios cubiertos
- Healthcheck (`/health`), login OAuth2 (web) y JSON (móvil), y rechazo de usuario inactivo (`403`).
- Rate limiter en login (`429` + `Retry-After`) y flujo completo del portal protegido `/docs/login` → `/openapi.json`.
- RBAC estricto en endpoints de estadísticas (`401`/`403`/`200`), mesas, productos, colaboradores y cobros.
- Flujo POS completo: apertura de comanda → descuento de stock → bloqueo de mesa ocupada (`409`) → cocina y alertas → cobro con propina en caja → prevención de doble cobro (`400`) y cancelación post-pago (`409`) → cancelación con restauración de stock → KPIs → generación de ticket PDF válido (`%PDF`).

---

## Estructura del Repositorio

```text
Coffee-Code/
├── .github/workflows/ci.yml   # CI: Ruff, Pytest, Flask smoke y validación Docker Compose
├── API/                       # Backend FastAPI, modelos SQLAlchemy, routers, reportes y tests
│   ├── app/data/              # Config, conexión DB, esquemas Pydantic v2 y seed idempotente
│   ├── app/models/            # Modelos relacionales (pedidos, ventas, mesas, productos, alertas)
│   ├── app/routers/           # auth, colaboradores, productos, mesas, pedidos, ventas, alertas, estadisticas
│   ├── app/reporting.py       # Utilidades de diseño para reportes PDF (ReportLab)
│   ├── tests/                 # Suite Pytest de autenticación, RBAC y flujo POS end-to-end
│   └── .env.template          # Plantilla de variables de entorno
├── web-flask/                 # Panel web administrativo BI (Flask 3 + Jinja2)
├── MovilReact/                # App móvil por roles (React Native + Expo SDK 57)
├── docker-compose.yml         # Orquestación PostgreSQL + FastAPI + Flask con healthchecks
└── LICENSE                    # Licencia MIT
```

---

## Licencia

Este proyecto está bajo la licencia **MIT**. Consulta [LICENSE](LICENSE) para más detalles.

Desarrollado por **Mauricio Rodriguez Molina** ([@Crayo0n](https://github.com/Crayo0n)) y colaboradores.
