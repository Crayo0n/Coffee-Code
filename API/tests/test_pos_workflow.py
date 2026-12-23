from decimal import Decimal


def _get_product(client, product_id: int):
    res = client.get("/api/productos")
    assert res.status_code == 200
    for prod in res.json():
        if prod["id"] == product_id:
            return prod
    raise AssertionError(f"Producto {product_id} no encontrado")


def _get_table(client, table_id: int):
    res = client.get("/api/mesas")
    assert res.status_code == 200
    for mesa in res.json():
        if mesa["id"] == table_id:
            return mesa
    raise AssertionError(f"Mesa {table_id} no encontrada")


def test_end_to_end_pos_order_kitchen_cashier_cancel_and_pdf(client, login_headers):
    mesero_h = login_headers("mau.mesero@coffeecode.com")
    cocina_h = login_headers("mau.cocina@coffeecode.com")
    caja_h = login_headers("mau.caja@coffeecode.com")
    admin_h = login_headers("mau@coffeecode.com")

    prod_before = _get_product(client, 1)
    initial_stock = prod_before["stock"]
    unit_price = Decimal(str(prod_before["price"]))

    # 1. MESERO crea pedido en Mesa 1 con 2x producto #1
    create_res = client.post(
        "/api/pedidos",
        json={
            "table_id": 1,
            "notes": "Sin azúcar",
            "detalles": [{"product_id": 1, "quantity": 2}],
        },
        headers=mesero_h,
    )
    assert create_res.status_code == 201
    order_id = create_res.json()["id"]
    detalle_id = create_res.json()["detalles"][0]["id"]
    assert _get_table(client, 1)["status"] == "busy"
    assert _get_product(client, 1)["stock"] == initial_stock - 2

    # 2. Validaciones de concurrencia, stock insuficiente y cantidad inválida
    dup_table = client.post(
        "/api/pedidos",
        json={"table_id": 1, "detalles": [{"product_id": 1, "quantity": 1}]},
        headers=mesero_h,
    )
    assert dup_table.status_code == 409

    too_much_stock = client.post(
        "/api/pedidos",
        json={"table_id": 2, "detalles": [{"product_id": 1, "quantity": 9999}]},
        headers=mesero_h,
    )
    assert too_much_stock.status_code == 400

    zero_qty = client.post(
        "/api/pedidos",
        json={"table_id": 2, "detalles": [{"product_id": 1, "quantity": 0}]},
        headers=mesero_h,
    )
    assert zero_qty.status_code == 422

    # 3. COCINA actualiza estados y alertas
    assert (
        client.put(
            f"/api/pedidos/{order_id}/detalles/{detalle_id}/status",
            json={"status": "LISTO"},
            headers=cocina_h,
        ).status_code
        == 200
    )
    assert (
        client.put(
            f"/api/pedidos/{order_id}/status",
            json={"status": "LISTO"},
            headers=cocina_h,
        ).status_code
        == 200
    )
    alert_res = client.post(
        "/api/alertas",
        json={"title": "Pedido listo", "description": "Mesa 1 lista para servir"},
        headers=cocina_h,
    )
    assert alert_res.status_code == 201
    alert_id = alert_res.json()["id"]
    assert client.put(f"/api/alertas/{alert_id}/read", headers=mesero_h).status_code == 200

    # 4. CAJA consulta detalle de ticket y cobra con propina
    detalles_res = client.get(f"/api/estadisticas/pedidos/{order_id}/detalles", headers=caja_h)
    assert detalles_res.status_code == 200

    cobro_res = client.post(
        "/api/ventas/cobrar",
        json={"order_id": order_id, "payment_method": "TARJETA", "tips": "10.00"},
        headers=caja_h,
    )
    assert cobro_res.status_code == 201
    expected_subtotal = unit_price * 2
    expected_total = expected_subtotal + Decimal("10.00")
    assert Decimal(str(cobro_res.json()["subtotal"])) == expected_subtotal
    assert Decimal(str(cobro_res.json()["total_paid"])) == expected_total
    assert _get_table(client, 1)["status"] == "available"

    # 5. Cobro duplicado, cancelar pedido pagado y propina negativa rechazados
    assert (
        client.post(
            "/api/ventas/cobrar",
            json={"order_id": order_id, "payment_method": "EFECTIVO", "tips": 0},
            headers=caja_h,
        ).status_code
        == 400
    )
    assert (
        client.put(
            f"/api/pedidos/{order_id}/status",
            json={"status": "CANCELADO"},
            headers=admin_h,
        ).status_code
        == 409
    )
    assert (
        client.post(
            "/api/ventas/cobrar",
            json={"order_id": order_id, "payment_method": "EFECTIVO", "tips": -5},
            headers=caja_h,
        ).status_code
        == 422
    )

    # 6. Cancelar pedido en Mesa 2 restaura stock, libera mesa y no cuenta como activo en KPIs
    order2 = client.post(
        "/api/pedidos",
        json={"table_id": 2, "detalles": [{"product_id": 1, "quantity": 3}]},
        headers=mesero_h,
    )
    assert order2.status_code == 201
    order2_id = order2.json()["id"]
    assert _get_product(client, 1)["stock"] == initial_stock - 5

    cancel_res = client.put(
        f"/api/pedidos/{order2_id}/status",
        json={"status": "CANCELADO"},
        headers=admin_h,
    )
    assert cancel_res.status_code == 200
    assert _get_table(client, 2)["status"] == "available"
    assert _get_product(client, 1)["stock"] == initial_stock - 2

    # Borrar mesa o producto con pedidos asociados -> 409 Conflict
    assert client.delete("/api/mesas/1", headers=admin_h).status_code == 409
    assert client.delete("/api/productos/1", headers=admin_h).status_code == 409

    kpis = client.get("/api/estadisticas/dashboard-kpis", headers=admin_h)
    assert kpis.status_code == 200
    assert kpis.json()["active_orders_count"] == 0
    assert Decimal(str(kpis.json()["sales_today"])) == expected_total

    # 7. ADMINISTRADOR exporta ticket PDF válido
    pdf_res = client.get(f"/api/estadisticas/pedidos/{order_id}/ticket/pdf", headers=admin_h)
    assert pdf_res.status_code == 200
    assert "application/pdf" in pdf_res.headers["content-type"]
    assert pdf_res.content.startswith(b"%PDF")
