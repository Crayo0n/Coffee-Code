def test_root_and_health(client):
    root = client.get("/")
    assert root.status_code == 200
    assert "Coffee-Code" in root.json()["servicio"]

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["base_de_datos"] == "conectada"


def test_web_and_mobile_login_and_inactive_user(client):
    web_ok = client.post(
        "/api/auth/login",
        data={"username": "mau@coffeecode.com", "password": "123"},
    )
    assert web_ok.status_code == 200
    assert "access_token" in web_ok.json()

    mobile_ok = client.post(
        "/api/auth/login-json",
        json={"username": "mau.mesero@coffeecode.com", "password": "123"},
    )
    assert mobile_ok.status_code == 200
    assert mobile_ok.json()["user"]["rol"] == "mesero"

    inactive = client.post(
        "/api/auth/login-json",
        json={"username": "mau.caja2@coffeecode.com", "password": "123"},
    )
    assert inactive.status_code == 403


def test_login_rate_limiter_returns_429(client):
    for _ in range(5):
        res = client.post(
            "/api/auth/login-json",
            json={"username": "mau@coffeecode.com", "password": "wrong-password"},
        )
        assert res.status_code == 401

    blocked = client.post(
        "/api/auth/login-json",
        json={"username": "mau@coffeecode.com", "password": "wrong-password"},
    )
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers


def test_protected_swagger_docs_flow(client):
    docs_redirect = client.get("/docs", follow_redirects=False)
    assert docs_redirect.status_code == 303
    assert docs_redirect.headers["location"] == "/docs/login"

    openapi_unauth = client.get("/openapi.json")
    assert openapi_unauth.status_code == 401

    login_docs = client.post(
        "/docs/login",
        data={"email": "mau@coffeecode.com", "password": "123"},
        follow_redirects=False,
    )
    assert login_docs.status_code == 303
    assert login_docs.headers["location"] == "/docs"

    openapi_auth = client.get("/openapi.json")
    assert openapi_auth.status_code == 200
    assert openapi_auth.json()["info"]["title"] == "API de Coffee-Code"


def test_estadisticas_and_mutations_rbac(client, login_headers):
    mesero_headers = login_headers("mau.mesero@coffeecode.com")
    cocina_headers = login_headers("mau.cocina@coffeecode.com")
    admin_headers = login_headers("mau@coffeecode.com")

    # Estadísticas sin autenticar -> 401; rol no admin -> 403; admin -> 200
    assert client.get("/api/estadisticas/dashboard-kpis").status_code == 401
    assert client.get("/api/estadisticas/reporte-financiero").status_code == 401
    assert client.get("/api/estadisticas/dashboard-kpis", headers=mesero_headers).status_code == 403
    assert client.get("/api/estadisticas/reporte-financiero", headers=mesero_headers).status_code == 403
    assert client.get("/api/estadisticas/dashboard-kpis", headers=admin_headers).status_code == 200
    assert client.get("/api/estadisticas/reporte-financiero", headers=admin_headers).status_code == 200

    # Mutaciones de mesas, productos y listado de colaboradores restringidas a ADMINISTRADOR
    assert client.post("/api/mesas", json={"number": 99}, headers=mesero_headers).status_code == 403
    assert client.delete("/api/mesas/1", headers=cocina_headers).status_code == 403
    assert (
        client.post(
            "/api/productos",
            json={"name": "Fake", "price": 10, "category_id": 1, "status_id": 1},
            headers=mesero_headers,
        ).status_code
        == 403
    )
    assert client.delete("/api/productos/1", headers=cocina_headers).status_code == 403
    assert client.get("/api/colaboradores", headers=mesero_headers).status_code == 403

    # Cobro restringido a CAJA y ADMINISTRADOR
    assert (
        client.post(
            "/api/ventas/cobrar",
            json={"order_id": 1, "payment_method": "EFECTIVO", "tips": 0},
            headers=mesero_headers,
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/ventas/cobrar",
            json={"order_id": 1, "payment_method": "EFECTIVO", "tips": 0},
            headers=cocina_headers,
        ).status_code
        == 403
    )
