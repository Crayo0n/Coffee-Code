from typing import Optional
from fastapi import Query
from fastapi.responses import FileResponse
import os
import tempfile
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
import datetime
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException
from starlette.background import BackgroundTask
from sqlalchemy import extract, func, desc
from sqlalchemy.orm import Session
from app.data.database import get_db
from app.models.historial_venta import HistorialVenta
from app.models.pedido import Pedido
from app.models.producto import Producto
from app.models.categoria import Categoria
from app.models.colaborador import Colaborador
from app.models.detalle_pedido import DetallePedido
from app.data.schemas.dashboard import DashboardMetrics
from app.security import get_current_user, require_roles
from app.reporting import (
    bar_chart,
    kpi_cards,
    page_footer,
    period_label,
    pie_chart,
    report_header,
    styled_table,
)

router = APIRouter(prefix="/api/estadisticas", tags=["Inteligencia de Negocio y Reportes"])

def get_date_range(periodo: str):
    today = datetime.date.today()
    if periodo == "ULTIMOSTRINTA":
        return today - datetime.timedelta(days=30), today
    elif periodo == "SEMANAL":
        return today - datetime.timedelta(days=7), today
    elif periodo == "ANUAL":
        return today.replace(month=1, day=1), today
    else: # ESTEMES (default)
        return today.replace(day=1), today

# --- ENDPOINT PARA KPIs DEL DASHBOARD ---
@router.get("/dashboard-kpis", response_model=DashboardMetrics)
def get_dashboard_kpis(
    db: Session = Depends(get_db),
    current_user: Colaborador = Depends(require_roles("ADMINISTRADOR")),
):
    today = datetime.date.today()
    sales_sum = db.query(func.sum(HistorialVenta.total_paid)).filter(HistorialVenta.date == today).scalar()
    sales_today = Decimal(str(sales_sum)) if sales_sum else Decimal("0.00")

    active_orders_count = db.query(Pedido).filter(Pedido.status.notin_(["PAGADO", "CANCELADO"])).count()
    total_products = db.query(Producto).count()
    total_users = db.query(Colaborador).count()

    return {
        "sales_today": sales_today,
        "active_orders_count": active_orders_count,
        "total_products": total_products,
        "total_users": total_users
    }

# --- ENDPOINT DE VENTAS Y ACTIVIDAD (SOLO DATOS REGISTRADOS) ---
@router.get("/reporte-financiero")
def get_reporte_financiero(
    periodo: str = "ESTEMES",
    db: Session = Depends(get_db),
    current_user: Colaborador = Depends(require_roles("ADMINISTRADOR")),
):
    start_date, end_date = get_date_range(periodo)
    sales = db.query(HistorialVenta).filter(
        HistorialVenta.date >= start_date,
        HistorialVenta.date <= end_date
    ).all()
    total_sales = sum(Decimal(str(ticket.total_paid or 0)) for ticket in sales)
    total_tickets = len(sales)
    average_ticket = total_sales / total_tickets if total_tickets else Decimal("0.00")

    # Los bloques se construyen con fechas reales. Para el reporte anual se
    # agrupa por mes; para los demás periodos se usan intervalos consecutivos
    # de siete días, incluso cuando el rango cruza de un mes a otro.
    buckets = []
    if periodo == "ANUAL":
        month_names = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
        for month in range(1, end_date.month + 1):
            bucket_sales = [ticket for ticket in sales if ticket.date.month == month]
            buckets.append((month_names[month - 1], bucket_sales))
    else:
        cursor = start_date
        while cursor <= end_date:
            bucket_end = min(cursor + datetime.timedelta(days=6), end_date)
            label = f"{cursor.strftime('%d/%m')}–{bucket_end.strftime('%d/%m')}"
            bucket_sales = [ticket for ticket in sales if cursor <= ticket.date <= bucket_end]
            buckets.append((label, bucket_sales))
            cursor = bucket_end + datetime.timedelta(days=1)

    semanas = []
    for label, bucket_sales in buckets:
        amount = sum(Decimal(str(ticket.total_paid or 0)) for ticket in bucket_sales)
        ticket_count = len(bucket_sales)
        semanas.append({
            "periodo": label,
            "ventas_brutas": amount,
            "tickets": ticket_count,
            "ticket_promedio": amount / ticket_count if ticket_count else Decimal("0.00"),
        })

    history_rows = db.query(
        extract("year", HistorialVenta.date).label("year"),
        extract("month", HistorialVenta.date).label("month"),
        func.sum(HistorialVenta.total_paid).label("sales"),
        func.count(HistorialVenta.ticket_id).label("tickets"),
    ).group_by("year", "month").order_by(desc("year"), desc("month")).limit(6).all()
    month_names = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"]
    historico = []
    for row in history_rows:
        month_sales = Decimal(str(row.sales or 0))
        month_tickets = int(row.tickets or 0)
        historico.append({
            "mes": f"{month_names[int(row.month) - 1]} {int(row.year)}",
            "ventas_brutas": month_sales,
            "tickets": month_tickets,
            "ticket_promedio": month_sales / month_tickets if month_tickets else Decimal("0.00"),
        })

    return {
        "ventas_brutas": total_sales,
        "tickets_emitidos": total_tickets,
        "ticket_promedio": average_ticket,
        "cost_data_available": False,
        "semanas": semanas,
        "historico": historico
    }
# --- ENDPOINT PARA REPORTE DE POPULARIDAD DE CATÁLOGO ---
@router.get("/reporte-productos")
def get_reporte_productos(
    periodo: str = "ESTEMES",
    db: Session = Depends(get_db),
    current_user: Colaborador = Depends(require_roles("ADMINISTRADOR")),
):
    start_date, end_date = get_date_range(periodo)
    results = db.query(
        Producto.name,
        Categoria.name.label("categoria"),
        func.sum(DetallePedido.quantity).label("vendidos"),
        Producto.price
    ).join(
        DetallePedido, Producto.id == DetallePedido.product_id
    ).join(
        Categoria, Producto.category_id == Categoria.id
    ).join(
        Pedido, DetallePedido.order_id == Pedido.id
    ).join(
        HistorialVenta, HistorialVenta.order_id == Pedido.id
    ).filter(
        Pedido.status == "PAGADO",
        HistorialVenta.date >= start_date,
        HistorialVenta.date <= end_date
    ).group_by(
        Producto.id, Categoria.id
    ).order_by(
        func.sum(DetallePedido.quantity).desc()
    ).all()

    products_report = []
    for r in results:
        recaudacion = Decimal(str(r.vendidos)) * Decimal(str(r.price))
        costo_promedio = Decimal(str(r.price)) * Decimal("0.40")
        margen_unitario = Decimal(str(r.price)) - costo_promedio

        products_report.append({
            "name": r.name,
            "category": r.categoria,
            "units_sold": r.vendidos,
            "price": r.price,
            "revenue": recaudacion,
            "cost_unit": costo_promedio,
            "margin_unit": margen_unitario
        })


    return products_report

# --- ENDPOINT PARA FLUJO HORARIO Y MÉTODOS DE PAGO ---
@router.get("/reporte-flujo")
def get_reporte_flujo(
    periodo: str = "ESTEMES",
    db: Session = Depends(get_db),
    current_user: Colaborador = Depends(require_roles("ADMINISTRADOR")),
):
    start_date, end_date = get_date_range(periodo)
    tarjeta_count = db.query(HistorialVenta).filter(
        HistorialVenta.payment_method == "TARJETA",
        HistorialVenta.date >= start_date,
        HistorialVenta.date <= end_date
    ).count()
    efectivo_count = db.query(HistorialVenta).filter(
        HistorialVenta.payment_method == "EFECTIVO",
        HistorialVenta.date >= start_date,
        HistorialVenta.date <= end_date
    ).count()
    total = tarjeta_count + efectivo_count

    tarjeta_pct = (tarjeta_count / total * 100) if total > 0 else 0.0
    efectivo_pct = (efectivo_count / total * 100) if total > 0 else 0.0

    sales = db.query(HistorialVenta).filter(
        HistorialVenta.date >= start_date,
        HistorialVenta.date <= end_date
    ).all()

    bloques = []
    # Calcular bloques reales desde la base de datos
    b1_sales = [s for s in sales if datetime.time(7, 0) <= s.hour < datetime.time(10, 0)]
    b2_sales = [s for s in sales if datetime.time(10, 0) <= s.hour < datetime.time(13, 0)]
    b3_sales = [s for s in sales if datetime.time(13, 0) <= s.hour < datetime.time(16, 0)]
    b4_sales = [s for s in sales if datetime.time(16, 0) <= s.hour <= datetime.time(23, 59) or datetime.time(0, 0) <= s.hour < datetime.time(7, 0)]

    ventas_bloques = [
        ("07:00 AM - 10:00 AM (Apertura y Desayunos)", b1_sales),
        ("10:00 AM - 01:00 PM (Hora Valle Mañana)", b2_sales),
        ("01:00 PM - 04:00 PM (Hora Almuerzo)", b3_sales),
        ("04:00 PM - 07:00 PM (Tarde y Cierre)", b4_sales)
    ]
    for label, block_sales in ventas_bloques:
        pedidos_count = len(block_sales)
        volumen = sum(Decimal(str(s.total_paid)) for s in block_sales)

        if pedidos_count >= 10:
            estado = "TRÁFICO CRÍTICO"
        elif pedidos_count >= 5:
            estado = "FLUJO ELEVADO"
        elif pedidos_count >= 2:
            estado = "FLUJO MODERADO"
        else:
            estado = "BAJO FLUJO"

        mesa_activa = "N/A"
        if block_sales:
            from collections import Counter
            mesa_counts = Counter(s.table_name for s in block_sales)
            mesa_activa = mesa_counts.most_common(1)[0][0]

        bloques.append({
            "periodo": label,
            "pedidos": pedidos_count,
            "volumen_ventas": volumen,
            "tiempo_prep": "N/A",
            "mesa_activa": mesa_activa,
            "estado": estado
        })

    # Calcular origen de pedidos
    total_orders = db.query(Pedido).join(HistorialVenta, HistorialVenta.order_id == Pedido.id).filter(
        HistorialVenta.date >= start_date,
        HistorialVenta.date <= end_date
    ).count()
    expo_orders = db.query(Pedido).join(Colaborador, Pedido.waiter_id == Colaborador.id).join(HistorialVenta, HistorialVenta.order_id == Pedido.id).filter(
        Colaborador.role == "MESERO",
        HistorialVenta.date >= start_date,
        HistorialVenta.date <= end_date
    ).count()
    caja_orders = total_orders - expo_orders

    expo_pct = round((expo_orders / total_orders * 100), 1) if total_orders > 0 else 0.0
    caja_pct = round((caja_orders / total_orders * 100), 1) if total_orders > 0 else 0.0

    return {
        "metodos_pago": {
            "tarjeta_porcentaje": round(tarjeta_pct, 1),
            "efectivo_porcentaje": round(efectivo_pct, 1),
            "tarjeta_tickets": tarjeta_count,
            "efectivo_tickets": efectivo_count
        },
        "origen_pedidos": {
            "expo_pedidos": expo_orders,
            "expo_porcentaje": expo_pct,
            "caja_pedidos": caja_orders,
            "caja_porcentaje": caja_pct
        },
        "bloques": bloques
    }


# === RECOVERED AND NEW ENDPOINTS ===

@router.get("/kpis")
def get_kpis(
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: Colaborador = Depends(require_roles("ADMINISTRADOR")),
):
    query_sales = db.query(func.sum(HistorialVenta.total_paid))
    query_orders = db.query(Pedido).join(HistorialVenta, Pedido.id == HistorialVenta.order_id)

    if start_date:
        query_sales = query_sales.filter(HistorialVenta.date >= start_date)
        query_orders = query_orders.filter(HistorialVenta.date >= start_date)
    if end_date:
        query_sales = query_sales.filter(HistorialVenta.date <= end_date)
        query_orders = query_orders.filter(HistorialVenta.date <= end_date)

    sales_sum = query_sales.scalar()
    ventas_del_dia = Decimal(str(sales_sum)) if sales_sum else Decimal("0.00")

    tickets_emitidos = query_orders.count()
    ticket_promedio = (ventas_del_dia / tickets_emitidos) if tickets_emitidos > 0 else Decimal("0.00")

    valor_inventario = db.query(func.sum(Producto.price * Producto.stock)).scalar() or Decimal("0.00")

    return {
        "ventas_del_dia": ventas_del_dia,
        "tickets_emitidos": tickets_emitidos,
        "ticket_promedio": ticket_promedio,
        "valor_inventario": valor_inventario
    }

@router.get("/historial")
def get_historial(
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: Colaborador = Depends(require_roles("ADMINISTRADOR")),
):
    query = db.query(HistorialVenta)
    if start_date:
        query = query.filter(HistorialVenta.date >= start_date)
    if end_date:
        query = query.filter(HistorialVenta.date <= end_date)

    ventas = query.order_by(HistorialVenta.ticket_id.desc()).all()

    historial = []
    for v in ventas:
        pedido = db.query(Pedido).filter(Pedido.id == v.order_id).first()
        cliente = "Público en General"
        mesa = v.table_name
        mesero = "Caja" # Simplification for now
        if pedido and pedido.waiter_id:
            colab = db.query(Colaborador).filter(Colaborador.id == pedido.waiter_id).first()
            if colab:
                mesero = colab.name

        articulos = len(pedido.detalles) if pedido else 0

        historial.append({
            "id": v.ticket_id,
            "order_id": v.order_id,
            "fecha_hora": f"{v.date.strftime('%Y-%m-%d')}, {v.hour.strftime('%H:%M:%S')}",
            "cliente": cliente,
            "mesa": mesa,
            "mesero": mesero,
            "articulos": articulos,
            "total": float(v.total_paid),
            "estado": pedido.status if pedido else "Completado"
        })

    return {"historial": historial}

@router.get("/pedidos/excel")
def exportar_pedidos_excel(
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: Colaborador = Depends(require_roles("ADMINISTRADOR")),
):
    query = db.query(Pedido).join(HistorialVenta, Pedido.id == HistorialVenta.order_id)
    if start_date:
        query = query.filter(HistorialVenta.date >= start_date)
    if end_date:
        query = query.filter(HistorialVenta.date <= end_date)
    pedidos = query.all()

    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.chart import BarChart, Reference

    wb = Workbook()
    ws = wb.active
    ws.title = "Reporte_Pedidos"
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = "A4"

    # Estilos
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="90694a", end_color="90694a", fill_type="solid")
    center_align = Alignment(horizontal="center", vertical="center")
    border = Border(left=Side(style='thin', color='d3b895'),
                    right=Side(style='thin', color='d3b895'),
                    top=Side(style='thin', color='d3b895'),
                    bottom=Side(style='thin', color='d3b895'))

    from openpyxl.drawing.image import Image as ExcelImage
    import os
    logo_path = r"/code/app/assets/logo.png"
    if os.path.exists(logo_path):
        img = ExcelImage(logo_path)
        img.width = 80
        img.height = 80
        ws.add_image(img, 'A1')

    ws.row_dimensions[1].height = 65
    ws.merge_cells('C1:D1')
    ws['C1'] = "Reporte de Pedidos"
    ws['C1'].font = Font(size=18, bold=True, color="90694a")
    ws['C1'].alignment = Alignment(horizontal="center", vertical="center")

    headers = ['ID Pedido', 'Mesa', 'Estado', 'Artículos']

    for col_num, header in enumerate(headers, 1):
        cell = ws.cell(row=3, column=col_num, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = center_align
        cell.border = border


    data = []
    for p in pedidos:
        mesa_txt = p.venta.table_name if p.venta and p.venta.table_name else (f"Mesa {p.mesa.number}" if p.mesa else "Mostrador")
        data.append([p.id, mesa_txt, p.status, len(p.detalles)])


    for row_num, row_data in enumerate(data, 4):
        for col_num, cell_value in enumerate(row_data, 1):
            cell = ws.cell(row=row_num, column=col_num, value=cell_value)
            cell.alignment = center_align
            cell.border = border

    if data:
        chart = BarChart()
        chart.type = "col"
        chart.style = 10
        chart.title = "Artículos por pedido"
        chart.y_axis.title = "Artículos"
        chart.x_axis.title = "Pedido"
        chart.height = 8
        chart.width = 14
        chart.add_data(Reference(ws, min_col=4, min_row=3, max_row=3 + len(data)), titles_from_data=True)
        chart.set_categories(Reference(ws, min_col=1, min_row=4, max_row=3 + len(data)))
        chart.legend = None
        ws.add_chart(chart, "F3")

    from openpyxl.utils import get_column_letter
    for idx, col in enumerate(ws.columns, 1):
        max_length = 0
        column = get_column_letter(idx)
        for cell in col:
            try:
                if len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except Exception:
                pass
        adjusted_width = (max_length + 4)
        ws.column_dimensions[column].width = adjusted_width

    file_path = os.path.join(tempfile.gettempdir(), "reporte_pedidos.xlsx")
    wb.save(file_path)
    return FileResponse(file_path, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": "attachment; filename=\"reporte_pedidos.xlsx\""})

@router.get("/pedidos/pdf")
def exportar_pedidos_pdf(
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: Colaborador = Depends(require_roles("ADMINISTRADOR")),
):
    query = db.query(Pedido).join(HistorialVenta, Pedido.id == HistorialVenta.order_id)
    if start_date:
        query = query.filter(HistorialVenta.date >= start_date)
    if end_date:
        query = query.filter(HistorialVenta.date <= end_date)
    pedidos = query.all()

    file_path = os.path.join(tempfile.gettempdir(), "reporte_pedidos.pdf")
    doc = SimpleDocTemplate(file_path, rightMargin=30, leftMargin=30, topMargin=50, bottomMargin=50, title="Pedidos", author="Coffee-Code")
    elementos = []

    elementos.extend(report_header("Reporte de pedidos", period_label(start_date, end_date)))
    elementos.append(kpi_cards([
        ("Pedidos", len(pedidos)),
        ("Artículos", sum(len(p.detalles) for p in pedidos)),
        ("Promedio / pedido", f"{(sum(len(p.detalles) for p in pedidos) / len(pedidos)) if pedidos else 0:.1f}"),
    ], width=500))
    elementos.append(Spacer(1, 14))
    elementos.append(bar_chart(
        "Volumen de artículos por pedido",
        [f"#{p.id}" for p in pedidos[:12]],
        [("Artículos", [len(p.detalles) for p in pedidos[:12]])],
        width=500,
        height=190,
    ))
    elementos.append(Spacer(1, 12))

    data = [["ID Pedido", "Mesa", "Estado", "Artículos"]]
    for p in pedidos:
        mesa_txt = p.venta.table_name if p.venta and p.venta.table_name else (f"Mesa {p.mesa.number}" if p.mesa else "Mostrador")
        data.append([str(p.id), mesa_txt, str(p.status), str(len(p.detalles))])

    t = styled_table(data, col_widths=[80, 150, 150, 100])
    elementos.append(t)
    doc.build(elementos, onFirstPage=page_footer, onLaterPages=page_footer)
    return FileResponse(file_path, media_type="application/pdf", headers={"Content-Disposition": "inline; filename=\"reporte_pedidos.pdf\""})

@router.get("/productos/excel")
def exportar_productos_excel(
    categoria: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: Colaborador = Depends(require_roles("ADMINISTRADOR")),
):
    query = db.query(Producto)
    if categoria and categoria != "ALL":
        query = query.join(Categoria).filter(Categoria.name == categoria)
    productos = query.all()

    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.chart import BarChart, PieChart, Reference
    from openpyxl.chart.label import DataLabelList
    from openpyxl.chart.series import DataPoint
    from openpyxl.chart.shapes import GraphicalProperties
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    ws = wb.active
    ws.title = "Datos_Productos"
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = "A4"

    # Estilos
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="90694a", end_color="90694a", fill_type="solid")
    center_align = Alignment(horizontal="center", vertical="center")
    border = Border(left=Side(style='thin', color='d3b895'),
                    right=Side(style='thin', color='d3b895'),
                    top=Side(style='thin', color='d3b895'),
                    bottom=Side(style='thin', color='d3b895'))

    from openpyxl.drawing.image import Image as ExcelImage
    import os
    logo_path = r"/code/app/assets/logo.png"
    if os.path.exists(logo_path):
        img = ExcelImage(logo_path)
        img.width = 80
        img.height = 80
        ws.add_image(img, 'A1')

    ws.row_dimensions[1].height = 65
    ws.merge_cells('C1:F1')
    ws['C1'] = "Reporte de Productos"
    ws['C1'].font = Font(size=18, bold=True, color="90694a")
    ws['C1'].alignment = Alignment(horizontal="center", vertical="center")

    headers = ['ID Producto', 'Nombre', 'Categoría', 'Precio', 'Stock', 'Valor inventario']

    for col_num, header in enumerate(headers, 1):
        cell = ws.cell(row=3, column=col_num, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = center_align
        cell.border = border


    data = []
    for p in productos:
        cat_name = p.categoria.name if p.categoria else "General"
        data.append([p.id, p.name, cat_name, float(p.price), int(p.stock or 0), float(p.price) * int(p.stock or 0)])


    for row_num, row_data in enumerate(data, 4):
        for col_num, cell_value in enumerate(row_data, 1):
            cell = ws.cell(row=row_num, column=col_num, value=cell_value)
            cell.alignment = center_align
            cell.border = border
            if col_num in (4, 6):
                cell.number_format = '$#,##0.00'

    dashboard = wb.create_sheet("Dashboard", 0)
    dashboard.sheet_view.showGridLines = False
    dashboard.sheet_properties.tabColor = "90694A"
    dashboard.merge_cells("B1:N1")
    dashboard["B1"] = "Dashboard de Inventario · Coffee-Code"
    dashboard["B1"].font = Font(size=20, bold=True, color="352728")
    dashboard.merge_cells("B2:N2")
    dashboard["B2"] = f"Categoría: {categoria if categoria and categoria != 'ALL' else 'Todas'} · Gráficas editables"
    dashboard["B2"].font = Font(size=9, color="756A6B")
    dashboard.row_dimensions[1].height = 38
    if os.path.exists(logo_path):
        dashboard_logo = ExcelImage(logo_path)
        dashboard_logo.width = 64
        dashboard_logo.height = 64
        dashboard.add_image(dashboard_logo, "A1")

    total_value = sum(row[5] for row in data)
    total_stock = sum(row[4] for row in data)
    low_stock = sum(1 for row in data if row[4] <= 5)
    summary = [("PRODUCTOS", len(data), "0"), ("UNIDADES", total_stock, "0"), ("VALOR INVENTARIO", total_value, '$#,##0.00'), ("STOCK BAJO", low_stock, "0")]
    for index, (label, value, number_format) in enumerate(summary):
        column = 1 + index * 3
        dashboard.cell(row=4, column=column, value=label)
        dashboard.cell(row=4, column=column + 1, value=value)
        dashboard.cell(row=4, column=column).font = Font(size=8, bold=True, color="756A6B")
        dashboard.cell(row=4, column=column + 1).font = Font(size=15, bold=True, color="352728")
        dashboard.cell(row=4, column=column).fill = dashboard.cell(row=4, column=column + 1).fill = PatternFill("solid", fgColor="F5EDE6")
        dashboard.cell(row=4, column=column + 1).number_format = number_format

    category_values = {}
    for row in data:
        category_values[row[2]] = category_values.get(row[2], 0) + row[5]
    dashboard["A8"], dashboard["B8"] = "Categoría", "Valor de inventario (MXN)"
    for row_number, (category_name, value) in enumerate(category_values.items(), 9):
        dashboard.cell(row=row_number, column=1, value=category_name)
        dashboard.cell(row=row_number, column=2, value=value).number_format = '$#,##0.00'
    for cell in (dashboard["A8"], dashboard["B8"]):
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="352728")

    if data:
        stock_chart = BarChart()
        stock_chart.type = "bar"
        stock_chart.style = 10
        stock_chart.title = "Stock disponible por producto"
        stock_chart.x_axis.title = "Unidades disponibles"
        stock_chart.y_axis.title = "Producto"
        stock_chart.height = 9
        stock_chart.width = 16
        stock_chart.add_data(Reference(ws, min_col=5, min_row=3, max_row=3 + len(data)), titles_from_data=True)
        stock_chart.set_categories(Reference(ws, min_col=2, min_row=4, max_row=3 + len(data)))
        stock_chart.legend.position = "b"
        stock_chart.dLbls = DataLabelList()
        stock_chart.dLbls.showVal = True
        stock_chart.series[0].graphicalProperties.solidFill = "3F7665"
        dashboard.add_chart(stock_chart, "D7")
    if category_values:
        value_chart = PieChart()
        value_chart.style = 10
        value_chart.title = "Participación del valor por categoría"
        value_chart.height = 9
        value_chart.width = 13
        value_chart.add_data(Reference(dashboard, min_col=2, min_row=8, max_row=8 + len(category_values)), titles_from_data=True)
        value_chart.set_categories(Reference(dashboard, min_col=1, min_row=9, max_row=8 + len(category_values)))
        value_chart.legend.position = "r"
        value_chart.dLbls = DataLabelList()
        value_chart.dLbls.showPercent = True
        palette = ["90694A", "3F7665", "C58A32", "B18475", "ABC2BA"]
        value_chart.series[0].data_points = [DataPoint(idx=index, spPr=GraphicalProperties(solidFill=color)) for index, color in enumerate(palette[:len(category_values)])]
        dashboard.add_chart(value_chart, "T7")
    for column in range(1, 34):
        dashboard.column_dimensions[get_column_letter(column)].width = 12

    for idx, col in enumerate(ws.columns, 1):
        max_length = 0
        column = get_column_letter(idx)
        for cell in col:
            try:
                if len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except Exception:
                pass
        adjusted_width = (max_length + 4)
        ws.column_dimensions[column].width = adjusted_width

    file_path = os.path.join(tempfile.gettempdir(), "reporte_productos.xlsx")
    wb.save(file_path)
    return FileResponse(file_path, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": "attachment; filename=\"reporte_productos.xlsx\""})

@router.get("/productos/pdf")
def exportar_productos_pdf(
    categoria: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: Colaborador = Depends(require_roles("ADMINISTRADOR")),
):
    query = db.query(Producto)
    if categoria and categoria != "ALL":
        query = query.join(Categoria).filter(Categoria.name == categoria)
    productos = query.all()

    file_path = os.path.join(tempfile.gettempdir(), "reporte_catalogo.pdf")
    doc = SimpleDocTemplate(file_path, rightMargin=30, leftMargin=30, topMargin=50, bottomMargin=50, title="Reporte Coffee-Code", author="Coffee-Code")
    elementos = []

    total_value = sum(float(p.price) * int(p.stock or 0) for p in productos)
    low_stock = sum(1 for p in productos if int(p.stock or 0) <= 5)
    elementos.extend(report_header("Catálogo e inventario", f"Categoría: {categoria if categoria and categoria != 'ALL' else 'Todas'}"))
    elementos.append(kpi_cards([
        ("Productos", len(productos)),
        ("Valor inventario", f"${total_value:,.2f}"),
        ("Stock bajo", low_stock),
    ], width=500))
    elementos.append(Spacer(1, 14))
    top_stock = sorted(productos, key=lambda item: int(item.stock or 0), reverse=True)[:10]
    elementos.append(bar_chart(
        "Disponibilidad por producto",
        [p.name for p in top_stock],
        [("Stock", [int(p.stock or 0) for p in top_stock])],
        width=500,
        height=190,
    ))
    elementos.append(Spacer(1, 12))

    data = [["ID", "Producto", "Categoría", "Precio", "Stock", "Valor"]]
    for p in productos:
        cat_name = p.categoria.name if p.categoria else "General"
        data.append([str(p.id), p.name, cat_name, f"${p.price:.2f}", str(int(p.stock or 0)), f"${float(p.price) * int(p.stock or 0):,.2f}"])

    t = styled_table(data, col_widths=[34, 145, 105, 65, 52, 82], font_size=7)
    elementos.append(t)
    doc.build(elementos, onFirstPage=page_footer, onLaterPages=page_footer)
    return FileResponse(file_path, media_type="application/pdf", headers={"Content-Disposition": "inline; filename=\"reporte_catalogo.pdf\""})

def validate_kpi_report_range(start_date: str, end_date: str) -> None:
    try:
        start = datetime.date.fromisoformat(start_date)
        end = datetime.date.fromisoformat(end_date)
    except ValueError:
        raise HTTPException(status_code=400, detail="Las fechas deben usar el formato AAAA-MM-DD")
    if start > end:
        raise HTTPException(status_code=400, detail="La fecha inicial no puede ser posterior a la fecha final")


@router.get("/kpis/excel")
def exportar_kpis_excel(
    start_date: str = Query(..., description="Fecha inicial en formato AAAA-MM-DD"),
    end_date: str = Query(..., description="Fecha final en formato AAAA-MM-DD"),
    db: Session = Depends(get_db),
    current_user: Colaborador = Depends(require_roles("ADMINISTRADOR")),
):
    validate_kpi_report_range(start_date, end_date)
    kpis = get_kpis(start_date, end_date, db)

    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.chart import BarChart, Reference

    wb = Workbook()
    ws = wb.active
    ws.title = "Reporte_KPIs"
    ws.sheet_view.showGridLines = False

    # Estilos
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="90694a", end_color="90694a", fill_type="solid")
    center_align = Alignment(horizontal="center", vertical="center")
    border = Border(left=Side(style='thin', color='d3b895'),
                    right=Side(style='thin', color='d3b895'),
                    top=Side(style='thin', color='d3b895'),
                    bottom=Side(style='thin', color='d3b895'))

    from openpyxl.drawing.image import Image as ExcelImage
    import os
    logo_path = r"/code/app/assets/logo.png"
    if os.path.exists(logo_path):
        img = ExcelImage(logo_path)
        img.width = 80
        img.height = 80
        ws.add_image(img, 'A1')

    ws.row_dimensions[1].height = 65
    ws.merge_cells('B1:C1')
    ws['B1'] = "Reporte de KPIs"
    ws['B1'].font = Font(size=18, bold=True, color="90694a")
    ws['B1'].alignment = Alignment(horizontal="center", vertical="center")

    headers = ['Métrica', 'Valor']

    for col_num, header in enumerate(headers, 1):
        cell = ws.cell(row=3, column=col_num, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = center_align
        cell.border = border


    data = [
        ["Ventas del Día", kpis['ventas_del_dia']],
        ["Tickets Emitidos", kpis['tickets_emitidos']],
        ["Ticket Promedio", kpis['ticket_promedio']],
        ["Valor de Inventario", kpis['valor_inventario']]
    ]


    for row_num, row_data in enumerate(data, 4):
        for col_num, cell_value in enumerate(row_data, 1):
            cell = ws.cell(row=row_num, column=col_num, value=cell_value)
            cell.alignment = center_align
            cell.border = border
            if col_num == 2 and row_num != 5:
                cell.number_format = '$#,##0.00'

    chart = BarChart()
    chart.type = "col"
    chart.style = 10
    chart.title = "Comparativa de indicadores"
    chart.y_axis.title = "Valor"
    chart.height = 8
    chart.width = 15
    chart.add_data(Reference(ws, min_col=2, min_row=3, max_row=7), titles_from_data=True)
    chart.set_categories(Reference(ws, min_col=1, min_row=4, max_row=7))
    chart.legend = None
    ws.add_chart(chart, "D3")

    from openpyxl.utils import get_column_letter
    for idx, col in enumerate(ws.columns, 1):
        max_length = 0
        column = get_column_letter(idx)
        for cell in col:
            try:
                if len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except Exception:
                pass
        adjusted_width = (max_length + 4)
        ws.column_dimensions[column].width = adjusted_width

    file_path = os.path.join(tempfile.gettempdir(), "reporte_kpis.xlsx")
    wb.save(file_path)
    return FileResponse(file_path, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": "attachment; filename=\"reporte_kpis.xlsx\""})

@router.get("/kpis/pdf")
def exportar_kpis_pdf(
    start_date: str = Query(..., description="Fecha inicial en formato AAAA-MM-DD"),
    end_date: str = Query(..., description="Fecha final en formato AAAA-MM-DD"),
    db: Session = Depends(get_db),
    current_user: Colaborador = Depends(require_roles("ADMINISTRADOR")),
):
    validate_kpi_report_range(start_date, end_date)
    kpis = get_kpis(start_date, end_date, db)
    file_path = os.path.join(tempfile.gettempdir(), "reporte_kpis.pdf")
    doc = SimpleDocTemplate(file_path, rightMargin=30, leftMargin=30, topMargin=50, bottomMargin=50, title="Reporte Coffee-Code", author="Coffee-Code")
    elementos = []
    elementos.extend(report_header("Indicadores ejecutivos", period_label(start_date, end_date)))
    elementos.append(kpi_cards([
        ("Ventas", f"${float(kpis['ventas_del_dia']):,.2f}"),
        ("Tickets", kpis['tickets_emitidos']),
        ("Ticket promedio", f"${float(kpis['ticket_promedio']):,.2f}"),
        ("Inventario", f"${float(kpis['valor_inventario']):,.2f}"),
    ], width=500))
    elementos.append(Spacer(1, 16))
    elementos.append(bar_chart(
        "Indicadores monetarios",
        ["Ventas", "Ticket promedio", "Inventario"],
        [("MXN", [kpis['ventas_del_dia'], kpis['ticket_promedio'], kpis['valor_inventario']])],
        width=500,
        height=205,
    ))
    elementos.append(Spacer(1, 13))

    data = [
        ["Métrica", "Valor"],
        ["Ventas del Día", f"${kpis['ventas_del_dia']:.2f}"],
        ["Tickets Emitidos", str(kpis['tickets_emitidos'])],
        ["Ticket Promedio", f"${kpis['ticket_promedio']:.2f}"],
        ["Valor de Inventario", f"${kpis['valor_inventario']:.2f}"]
    ]

    t = styled_table(data, col_widths=[250, 250])
    elementos.append(t)
    doc.build(elementos, onFirstPage=page_footer, onLaterPages=page_footer)
    return FileResponse(file_path, media_type="application/pdf", headers={"Content-Disposition": "inline; filename=\"reporte_kpis.pdf\""})



@router.get("/pedidos/{pedido_id}/ticket/pdf")
def exportar_ticket_pdf(
    pedido_id: int,
    db: Session = Depends(get_db),
    current_user: Colaborador = Depends(get_current_user),
):
    from reportlab.lib.enums import TA_CENTER, TA_RIGHT
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Spacer, Image
    from reportlab.lib.units import mm
    from xml.sax.saxutils import escape

    pedido = db.query(Pedido).filter(Pedido.id == pedido_id).first()
    if not pedido:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")

    venta = db.query(HistorialVenta).filter(HistorialVenta.order_id == pedido_id).first()
    detalles = db.query(DetallePedido).filter(DetallePedido.order_id == pedido_id).all()
    productos = {p.id: p for p in db.query(Producto).all()}

    temp_file = tempfile.NamedTemporaryFile(prefix=f"ticket_{pedido_id}_", suffix=".pdf", delete=False)
    file_path = temp_file.name
    temp_file.close()

    # Formato térmico de 80 mm con alto dinámico para evitar recortes.
    page_height = max(190, 150 + (len(detalles) * 12)) * mm
    doc = SimpleDocTemplate(
        file_path,
        pagesize=(80 * mm, page_height),
        rightMargin=3 * mm,
        leftMargin=3 * mm,
        topMargin=4 * mm,
        bottomMargin=4 * mm,
        title=f"Ticket Coffee-Code #{pedido_id}",
        author="Coffee-Code",
    )
    elementos = []

    styles = getSampleStyleSheet()
    center_style = ParagraphStyle("TicketCenter", parent=styles["Normal"], alignment=TA_CENTER, fontSize=7.5, leading=10, textColor=colors.HexColor("#756A6B"))
    brand_style = ParagraphStyle("TicketBrand", parent=center_style, fontSize=15, leading=18, textColor=colors.HexColor("#352728"), fontName="Helvetica-Bold")
    eyebrow_style = ParagraphStyle("TicketEyebrow", parent=center_style, fontSize=6, leading=8, textColor=colors.HexColor("#90694A"), fontName="Helvetica-Bold", spaceAfter=2)
    info_label = ParagraphStyle("TicketLabel", parent=styles["Normal"], fontSize=6.5, leading=9, textColor=colors.HexColor("#8B7F7A"), fontName="Helvetica-Bold")
    info_value = ParagraphStyle("TicketValue", parent=styles["Normal"], fontSize=7, leading=9, textColor=colors.HexColor("#352728"), alignment=TA_RIGHT)
    item_style = ParagraphStyle("TicketItem", parent=styles["Normal"], fontSize=6.6, leading=8, textColor=colors.HexColor("#352728"))

    logo_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", "logo.png")
    if os.path.exists(logo_path):
        img = Image(logo_path, width=44, height=44)
        img.hAlign = "CENTER"
        elementos.append(img)
        elementos.append(Spacer(1, 4))

    folio = venta.ticket_id if venta else pedido.id
    fecha_str = f"{venta.date.strftime('%d/%m/%Y')} · {str(venta.hour)[:8]}" if venta else "Sin fecha registrada"
    estado_str = pedido.status.upper() if pedido.status else "COMPLETADO"
    mesa_str = venta.table_name if venta else (f"Mesa {pedido.mesa.number}" if pedido.mesa else "Mostrador")
    mesero_str = pedido.waiter.name if pedido.waiter else "Caja"
    payment_method = venta.payment_method if venta and venta.payment_method else "N/A"
    cashier = venta.cashier_email if venta and venta.cashier_email else "Coffee-Code"

    elementos.append(Paragraph("COFFEE-CODE", eyebrow_style))
    elementos.append(Paragraph("Ticket de venta", brand_style))
    elementos.append(Paragraph("Café, servicio y tecnología", center_style))
    elementos.append(Spacer(1, 7))

    folio_table = Table([[Paragraph("FOLIO", info_label), Paragraph(f"#{int(folio):05d}", info_value)]], colWidths=[60, 149])
    folio_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F5EDE6")),
        ("BOX", (0, 0), (-1, -1), .6, colors.HexColor("#E1D4C9")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    elementos.append(folio_table)
    elementos.append(Spacer(1, 7))

    info_data = [
        [Paragraph("FECHA", info_label), Paragraph(fecha_str, info_value)],
        [Paragraph("SERVICIO", info_label), Paragraph(escape(str(mesa_str)), info_value)],
        [Paragraph("ATENDIÓ", info_label), Paragraph(escape(str(mesero_str)), info_value)],
        [Paragraph("CAJA", info_label), Paragraph(escape(str(cashier)), info_value)],
        [Paragraph("PAGO", info_label), Paragraph(escape(str(payment_method)), info_value)],
    ]
    info_table = Table(info_data, colWidths=[60, 149])
    info_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LINEBELOW", (0, -1), (-1, -1), .5, colors.HexColor("#D8CEC7")),
        ("LEFTPADDING", (0, 0), (-1, -1), 2),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    elementos.append(info_table)
    elementos.append(Spacer(1, 8))

    tabla_data = [["CANT.", "PRODUCTO", "P. UNIT.", "IMPORTE"]]
    subtotal = 0.0
    for d in detalles:
        p = productos.get(d.product_id)
        if p:
            sub = float(p.price) * int(d.quantity)
            subtotal += sub
            tabla_data.append([str(d.quantity), Paragraph(escape(p.name), item_style), f"${float(p.price):.2f}", f"${sub:.2f}"])

    t = Table(tabla_data, colWidths=[28, 91, 43, 47], repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#352728")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 5.8),
        ("ALIGN", (0, 0), (0, -1), "CENTER"),
        ("ALIGN", (2, 0), (-1, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#FAF7F4")]),
        ("LINEBELOW", (0, 1), (-1, -1), .25, colors.HexColor("#E5DDD7")),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    elementos.append(t)
    elementos.append(Spacer(1, 8))

    tips = float(venta.tips or 0) if venta else 0.0
    recorded_total = float(venta.total_paid) if venta and venta.total_paid is not None else subtotal + tips
    total_data = [["Subtotal", f"${subtotal:,.2f}"]]
    if tips:
        total_data.append(["Propina", f"${tips:,.2f}"])
    total_data.append(["TOTAL", f"${recorded_total:,.2f}"])
    total_table = Table(total_data, colWidths=[76, 76])
    total_table.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -2), 7),
        ("FONTSIZE", (0, -1), (-1, -1), 10),
        ("TEXTCOLOR", (0, 0), (-1, -2), colors.HexColor("#756A6B")),
        ("TEXTCOLOR", (0, -1), (-1, -1), colors.HexColor("#352728")),
        ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#F5EDE6")),
        ("LINEABOVE", (0, -1), (-1, -1), .8, colors.HexColor("#90694A")),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
    ]))
    layout = Table([["", total_table]], colWidths=[57, 152])
    layout.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    elementos.append(layout)

    elementos.append(Spacer(1, 13))
    status_table = Table([[f"ESTADO · {estado_str}"]], colWidths=[209])
    status_table.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 6.5),
        ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#3F7665")),
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#EAF4F0")),
        ("BOX", (0, 0), (-1, -1), .5, colors.HexColor("#BFD7CE")),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    elementos.append(status_table)
    elementos.append(Spacer(1, 10))
    elementos.append(Paragraph("<b>Gracias por elegir Coffee-Code</b><br/>Conserva este ticket para cualquier aclaración.", center_style))
    elementos.append(Spacer(1, 5))
    elementos.append(Paragraph(f"Documento CC-{int(folio):05d} · Pedido #{pedido.id}", ParagraphStyle("TicketCode", parent=center_style, fontSize=5.5, textColor=colors.HexColor("#AAA09B"))))

    doc.build(elementos)
    return FileResponse(
        file_path,
        media_type="application/pdf",
        filename=f"ticket_{pedido_id}.pdf",
        content_disposition_type="inline",
        background=BackgroundTask(os.unlink, file_path),
    )


@router.get("/historial/excel")
def exportar_historial_excel(
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: Colaborador = Depends(require_roles("ADMINISTRADOR")),
):
    query = db.query(HistorialVenta)
    if start_date:
        query = query.filter(HistorialVenta.date >= start_date)
    if end_date:
        query = query.filter(HistorialVenta.date <= end_date)
    ventas = query.order_by(desc(HistorialVenta.date), desc(HistorialVenta.hour)).all()

    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.chart import LineChart, PieChart, Reference

    wb = Workbook()
    ws = wb.active
    ws.title = "Datos_Ventas"
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = "A4"

    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="90694a", end_color="90694a", fill_type="solid")
    center_align = Alignment(horizontal="center", vertical="center")
    border = Border(left=Side(style='thin', color='d3b895'), right=Side(style='thin', color='d3b895'), top=Side(style='thin', color='d3b895'), bottom=Side(style='thin', color='d3b895'))

    from openpyxl.drawing.image import Image as ExcelImage
    import os
    logo_path = r"/code/app/assets/logo.png"
    if os.path.exists(logo_path):
        img = ExcelImage(logo_path)
        img.width = 80
        img.height = 80
        ws.add_image(img, 'A1')

    ws.row_dimensions[1].height = 65
    ws.merge_cells('C1:F1')
    ws['C1'] = "Reporte de Historial de Ventas"
    ws['C1'].font = Font(size=18, bold=True, color="90694a")
    ws['C1'].alignment = Alignment(horizontal="center", vertical="center")

    headers = ['ID Venta', 'Fecha y Hora', 'Cliente', 'Mesa', 'Mesero', 'Artículos', 'Total', 'Estado']
    for col_num, header in enumerate(headers, 1):
        cell = ws.cell(row=3, column=col_num, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = center_align
        cell.border = border

    data = []
    for v in ventas:
        pedido = db.query(Pedido).filter(Pedido.id == v.order_id).first()
        cliente = "Público en General"
        mesa = v.table_name
        mesero = pedido.waiter.name if pedido and pedido.waiter else v.cashier_email
        estado = pedido.status if pedido else "PAGADO"
        dt_str = f"{v.date.strftime('%Y-%m-%d')} {v.hour.strftime('%H:%M:%S')}"
        data.append([v.ticket_id, dt_str, cliente, mesa, mesero, len(pedido.detalles) if pedido else 0, f"${v.total_paid:.2f}", estado])

    for row_num, row_data in enumerate(data, 4):
        for col_num, cell_value in enumerate(row_data, 1):
            cell = ws.cell(row=row_num, column=col_num, value=cell_value)
            cell.alignment = center_align
            cell.border = border

    # Hoja ejecutiva con indicadores y gráficas nativas editables.
    dashboard = wb.create_sheet("Dashboard", 0)
    dashboard.sheet_view.showGridLines = False
    dashboard.sheet_properties.tabColor = "90694A"
    dashboard.merge_cells("B1:H1")
    dashboard["B1"] = "Dashboard de Ventas · Coffee-Code"
    dashboard["B1"].font = Font(size=20, bold=True, color="352728")
    dashboard["B1"].alignment = Alignment(vertical="center")
    dashboard.merge_cells("B2:H2")
    dashboard["B2"] = period_label(start_date, end_date)
    dashboard["B2"].font = Font(size=9, color="756A6B")
    dashboard.row_dimensions[1].height = 36

    from openpyxl.drawing.image import Image as ExcelImage
    logo_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", "logo.png")
    if os.path.exists(logo_path):
        logo = ExcelImage(logo_path)
        logo.width = 62
        logo.height = 62
        dashboard.add_image(logo, "A1")

    total_sales = sum(float(v.total_paid or 0) for v in ventas)
    dashboard["A4"], dashboard["B4"] = "VENTAS TOTALES", total_sales
    dashboard["D4"], dashboard["E4"] = "TICKETS", len(ventas)
    dashboard["G4"], dashboard["H4"] = "TICKET PROMEDIO", total_sales / len(ventas) if ventas else 0
    for label_cell, value_cell in (("A4", "B4"), ("D4", "E4"), ("G4", "H4")):
        dashboard[label_cell].font = Font(size=8, bold=True, color="756A6B")
        dashboard[value_cell].font = Font(size=15, bold=True, color="352728")
        dashboard[label_cell].fill = dashboard[value_cell].fill = PatternFill("solid", fgColor="F5EDE6")
        dashboard[label_cell].alignment = dashboard[value_cell].alignment = Alignment(vertical="center")
    dashboard["B4"].number_format = dashboard["H4"].number_format = '$#,##0.00'
    dashboard.row_dimensions[4].height = 32

    daily_totals = {}
    payment_totals = {}
    for sale in ventas:
        day = sale.date.strftime("%d/%m/%Y")
        daily_totals[day] = daily_totals.get(day, 0) + float(sale.total_paid or 0)
        method = sale.payment_method or "OTRO"
        payment_totals[method] = payment_totals.get(method, 0) + 1

    dashboard["A8"], dashboard["B8"] = "Fecha", "Ventas"
    for row, (day, amount) in enumerate(daily_totals.items(), 9):
        dashboard.cell(row=row, column=1, value=day)
        dashboard.cell(row=row, column=2, value=amount).number_format = '$#,##0.00'
    dashboard["D8"], dashboard["E8"] = "Método", "Tickets"
    for row, (method, count) in enumerate(payment_totals.items(), 9):
        dashboard.cell(row=row, column=4, value=method)
        dashboard.cell(row=row, column=5, value=count)
    for cell in (dashboard["A8"], dashboard["B8"], dashboard["D8"], dashboard["E8"]):
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="352728")

    if daily_totals:
        sales_chart = LineChart()
        sales_chart.style = 13
        sales_chart.title = "Evolución de ventas"
        sales_chart.y_axis.title = "MXN"
        sales_chart.height = 8
        sales_chart.width = 15
        sales_chart.add_data(Reference(dashboard, min_col=2, min_row=8, max_row=8 + len(daily_totals)), titles_from_data=True)
        sales_chart.set_categories(Reference(dashboard, min_col=1, min_row=9, max_row=8 + len(daily_totals)))
        dashboard.add_chart(sales_chart, "G7")
    if payment_totals:
        payment_chart = PieChart()
        payment_chart.style = 10
        payment_chart.title = "Métodos de pago"
        payment_chart.height = 7
        payment_chart.width = 10
        payment_chart.add_data(Reference(dashboard, min_col=5, min_row=8, max_row=8 + len(payment_totals)), titles_from_data=True)
        payment_chart.set_categories(Reference(dashboard, min_col=4, min_row=9, max_row=8 + len(payment_totals)))
        dashboard.add_chart(payment_chart, "G23")
    for column, width in {"A": 18, "B": 16, "C": 4, "D": 18, "E": 13, "F": 4, "G": 18, "H": 18}.items():
        dashboard.column_dimensions[column].width = width

    from openpyxl.utils import get_column_letter
    for idx, col in enumerate(ws.columns, 1):
        max_length = 0
        column = get_column_letter(idx)
        for cell in col:
            try:
                if len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except Exception:
                pass
        adjusted_width = (max_length + 2)
        ws.column_dimensions[column].width = adjusted_width

    import tempfile
    import os
    file_path = os.path.join(tempfile.gettempdir(), "historial_ventas.xlsx")
    wb.save(file_path)
    return FileResponse(file_path, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": "attachment; filename=historial_ventas.xlsx"})


@router.get("/historial/pdf")
def exportar_historial_pdf(
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: Colaborador = Depends(require_roles("ADMINISTRADOR")),
):
    query = db.query(HistorialVenta)
    if start_date:
        query = query.filter(HistorialVenta.date >= start_date)
    if end_date:
        query = query.filter(HistorialVenta.date <= end_date)
    ventas = query.order_by(desc(HistorialVenta.date), desc(HistorialVenta.hour)).all()

    from reportlab.lib.pagesizes import landscape
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet

    import tempfile
    import os
    file_path = os.path.join(tempfile.gettempdir(), "historial_ventas.pdf")
    doc = SimpleDocTemplate(file_path, pagesize=landscape(letter), rightMargin=30, leftMargin=30, topMargin=30, bottomMargin=30)

    styles = getSampleStyleSheet()
    elementos = []


    elementos.extend(report_header("Historial de ventas", period_label(start_date, end_date)))
    total_sales = sum(float(v.total_paid or 0) for v in ventas)
    elementos.append(kpi_cards([
        ("Ventas totales", f"${total_sales:,.2f}"),
        ("Tickets", len(ventas)),
        ("Ticket promedio", f"${(total_sales / len(ventas)) if ventas else 0:,.2f}"),
    ], width=700))
    elementos.append(Spacer(1, 13))
    daily_totals = {}
    payment_totals = {}
    for sale in ventas:
        day = sale.date.strftime("%d/%m")
        daily_totals[day] = daily_totals.get(day, 0) + float(sale.total_paid or 0)
        method = sale.payment_method or "OTRO"
        payment_totals[method] = payment_totals.get(method, 0) + 1
    charts = Table([[
        bar_chart("Ventas por día", list(daily_totals.keys()), [("Ventas", list(daily_totals.values()))], width=430, height=205),
        pie_chart("Métodos de pago", list(payment_totals.keys()), list(payment_totals.values()), width=250, height=205),
    ]], colWidths=[440, 260])
    charts.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    elementos.append(charts)
    elementos.append(Spacer(1, 12))

    data = [['ID', 'Fecha y Hora', 'Cliente', 'Mesa', 'Mesero', 'Artículos', 'Total', 'Estado']]

    for v in ventas:
        pedido = db.query(Pedido).filter(Pedido.id == v.order_id).first()
        cliente = "Público en General"
        mesa = v.table_name
        mesero = pedido.waiter.name if pedido and pedido.waiter else v.cashier_email
        estado = pedido.status if pedido else "PAGADO"
        dt_str = f"{v.date.strftime('%Y-%m-%d')}\n{v.hour.strftime('%H:%M:%S')}"
        data.append([str(v.ticket_id), Paragraph(dt_str, styles["Normal"]), cliente, mesa, mesero, str(len(pedido.detalles) if pedido else 0), f"${v.total_paid:.2f}", estado])

    t = styled_table(data, col_widths=[40, 90, 110, 60, 110, 60, 80, 80], font_size=7)

    elementos.append(t)
    doc.build(elementos, onFirstPage=page_footer, onLaterPages=page_footer)
    return FileResponse(file_path, media_type="application/pdf", headers={"Content-Disposition": "inline; filename=historial_ventas.pdf"})


@router.get("/pedidos/{pedido_id}/detalles")
def get_pedido_detalles(
    pedido_id: int,
    db: Session = Depends(get_db),
    current_user: Colaborador = Depends(get_current_user),
):
    pedido = db.query(Pedido).filter(Pedido.id == pedido_id).first()
    if not pedido:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")

    venta = db.query(HistorialVenta).filter(HistorialVenta.order_id == pedido_id).first()
    detalles = db.query(DetallePedido).filter(DetallePedido.order_id == pedido_id).all()
    productos = {p.id: p for p in db.query(Producto).all()}

    items = []
    for d in detalles:
        p = productos.get(d.product_id)
        if p:
            items.append({
                "nombre": p.name,
                "cantidad": d.quantity,
                "precio": float(p.price),
                "importe": float(p.price) * int(d.quantity)
            })

    cliente = "Público en General"
    mesa = venta.table_name if venta else (f"Mesa {pedido.mesa.number}" if pedido.mesa else "Mostrador")
    mesero = pedido.waiter.name if pedido.waiter else "Caja"

    tips = venta.tips if venta and venta.tips is not None else 0.0
    total_paid = venta.total_paid if venta and venta.total_paid is not None else sum(i["importe"] for i in items)

    return {
        "id_venta": venta.ticket_id if venta else pedido.id,
        "fecha": str(venta.date) if venta else "",
        "hora": str(venta.hour) if venta else "",
        "cliente": cliente,
        "mesa": mesa,
        "mesero": mesero,
        "items": items,
        "subtotal": (total_paid - tips),
        "propina": tips,
        "total": total_paid,
        "metodo_pago": venta.payment_method if venta else "N/A",
        "estado": pedido.status
    }

@router.get("/graficas/excel")
def exportar_graficas_excel(
    periodo: str = "ESTEMES",
    db: Session = Depends(get_db),
    current_user: Colaborador = Depends(require_roles("ADMINISTRADOR")),
):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.chart import BarChart, LineChart, Reference
    import tempfile
    import os

    fin_data = get_reporte_financiero(periodo, db)
    prod_data = get_reporte_productos(periodo, db)
    if periodo == "ESTEMES" and not prod_data and float(fin_data.get("ventas_brutas", 0) or 0) == 0:
        periodo = "ULTIMOSTRINTA"
        fin_data = get_reporte_financiero(periodo, db)
        prod_data = get_reporte_productos(periodo, db)

    wb = Workbook()
    ws = wb.active
    ws.title = "Datos_Financieros"
    ws.sheet_view.showGridLines = False

    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="90694a", end_color="90694a", fill_type="solid")
    center_align = Alignment(horizontal="center", vertical="center")
    border = Border(left=Side(style='thin', color='d3b895'),
                    right=Side(style='thin', color='d3b895'),
                    top=Side(style='thin', color='d3b895'),
                    bottom=Side(style='thin', color='d3b895'))

    ws.append(["Periodo", "Ventas cobradas (MXN)", "Tickets emitidos", "Ticket promedio (MXN)"])
    for col_num in range(1, 5):
        cell = ws.cell(row=1, column=col_num)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = center_align
        cell.border = border

    for idx, s in enumerate(fin_data['semanas'], 2):
        ws.cell(row=idx, column=1, value=s['periodo'])
        ws.cell(row=idx, column=2, value=float(s['ventas_brutas']))
        ws.cell(row=idx, column=3, value=int(s['tickets']))
        ws.cell(row=idx, column=4, value=float(s['ticket_promedio']))
        ws.cell(row=idx, column=2).number_format = '$#,##0.00'
        ws.cell(row=idx, column=4).number_format = '$#,##0.00'

    ws2 = wb.create_sheet(title="Datos_Productos")
    ws2.sheet_view.showGridLines = False
    ws2.append(["Producto", "Categoría", "Unidades Vendidas", "Recaudación"])
    for col_num in range(1, 5):
        cell = ws2.cell(row=1, column=col_num)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = center_align
        cell.border = border

    for idx, p in enumerate(prod_data[:10], 2):
        ws2.cell(row=idx, column=1, value=p['name'])
        ws2.cell(row=idx, column=2, value=p['category'])
        ws2.cell(row=idx, column=3, value=p['units_sold'])
        ws2.cell(row=idx, column=4, value=float(p['revenue']))

    # Dashboard visual: las gráficas son objetos nativos y editables en Excel.
    dashboard = wb.create_sheet("Dashboard", 0)
    dashboard.sheet_view.showGridLines = False
    dashboard.sheet_properties.tabColor = "90694A"
    dashboard.merge_cells("B1:N1")
    dashboard["B1"] = "Dashboard de ventas · Coffee-Code"
    dashboard["B1"].font = Font(size=21, bold=True, color="352728")
    dashboard.merge_cells("B2:N2")
    dashboard["B2"] = period_label(periodo=periodo)
    dashboard["B2"].font = Font(size=9, color="756A6B")
    dashboard.row_dimensions[1].height = 38
    from openpyxl.drawing.image import Image as ExcelImage
    logo_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", "logo.png")
    if os.path.exists(logo_path):
        logo = ExcelImage(logo_path)
        logo.width = 64
        logo.height = 64
        dashboard.add_image(logo, "A1")

    summary = [
        ("VENTAS COBRADAS", float(fin_data['ventas_brutas']), '$#,##0.00'),
        ("TICKETS", int(fin_data['tickets_emitidos']), '0'),
        ("TICKET PROMEDIO", float(fin_data['ticket_promedio']), '$#,##0.00'),
        ("UNIDADES VENDIDAS", sum(int(product['units_sold']) for product in prod_data), '0'),
    ]
    for index, (label, value, number_format) in enumerate(summary):
        column = 1 + index * 3
        dashboard.cell(row=4, column=column, value=label)
        dashboard.cell(row=4, column=column + 1, value=value)
        dashboard.cell(row=4, column=column).font = Font(size=8, bold=True, color="756A6B")
        dashboard.cell(row=4, column=column + 1).font = Font(size=15, bold=True, color="352728")
        dashboard.cell(row=4, column=column).fill = dashboard.cell(row=4, column=column + 1).fill = PatternFill("solid", fgColor="F5EDE6")
        dashboard.cell(row=4, column=column + 1).number_format = number_format

    finance_chart = BarChart()
    finance_chart.type = "col"
    finance_chart.style = 10
    finance_chart.title = "Ventas cobradas por periodo"
    finance_chart.y_axis.title = "MXN"
    finance_chart.height = 9
    finance_chart.width = 17
    finance_chart.add_data(Reference(ws, min_col=2, min_row=1, max_row=1 + len(fin_data['semanas'])), titles_from_data=True)
    finance_chart.set_categories(Reference(ws, min_col=1, min_row=2, max_row=1 + len(fin_data['semanas'])))
    dashboard.add_chart(finance_chart, "A7")

    ticket_chart = LineChart()
    ticket_chart.style = 13
    ticket_chart.title = "Tickets emitidos por periodo"
    ticket_chart.y_axis.title = "Tickets"
    ticket_chart.height = 9
    ticket_chart.width = 15
    ticket_chart.add_data(Reference(ws, min_col=3, min_row=1, max_row=1 + len(fin_data['semanas'])), titles_from_data=True)
    ticket_chart.set_categories(Reference(ws, min_col=1, min_row=2, max_row=1 + len(fin_data['semanas'])))
    dashboard.add_chart(ticket_chart, "J7")

    if prod_data:
        product_chart = BarChart()
        product_chart.type = "bar"
        product_chart.style = 10
        product_chart.title = "Top productos por unidades"
        product_chart.x_axis.title = "Unidades"
        product_chart.height = 9
        product_chart.width = 15
        product_chart.add_data(Reference(ws2, min_col=3, min_row=1, max_row=1 + min(len(prod_data), 10)), titles_from_data=True)
        product_chart.set_categories(Reference(ws2, min_col=1, min_row=2, max_row=1 + min(len(prod_data), 10)))
        product_chart.legend = None
        dashboard.add_chart(product_chart, "A25")
    for column in range(1, 16):
        dashboard.column_dimensions[__import__('openpyxl').utils.get_column_letter(column)].width = 13

    file_path = os.path.join(tempfile.gettempdir(), "reporte_graficas.xlsx")
    wb.save(file_path)
    return FileResponse(file_path, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": "attachment; filename=\"reporte_graficas.xlsx\""})


@router.get("/graficas/pdf")
def exportar_graficas_pdf(
    periodo: str = "ESTEMES",
    db: Session = Depends(get_db),
    current_user: Colaborador = Depends(require_roles("ADMINISTRADOR")),
):
    import tempfile
    import os

    fin_data = get_reporte_financiero(periodo, db)
    prod_data = get_reporte_productos(periodo, db)
    if periodo == "ESTEMES" and not prod_data and float(fin_data.get("ventas_brutas", 0) or 0) == 0:
        periodo = "ULTIMOSTRINTA"
        fin_data = get_reporte_financiero(periodo, db)
        prod_data = get_reporte_productos(periodo, db)

    file_path = os.path.join(tempfile.gettempdir(), "reporte_graficas.pdf")
    doc = SimpleDocTemplate(file_path, rightMargin=30, leftMargin=30, topMargin=50, bottomMargin=50, title="Reporte Gráficas", author="Coffee-Code")
    elementos = []

    elementos.extend(report_header("Ventas y actividad", period_label(periodo=periodo)))
    elementos.append(kpi_cards([
        ("Ventas cobradas", f"${float(fin_data['ventas_brutas']):,.2f}"),
        ("Tickets", f"{int(fin_data['tickets_emitidos']):,}"),
        ("Ticket promedio", f"${float(fin_data['ticket_promedio']):,.2f}"),
        ("Unidades", f"{sum(int(product['units_sold']) for product in prod_data):,}"),
    ], width=500))
    elementos.append(Spacer(1, 14))
    elementos.append(bar_chart(
        "Ventas cobradas por periodo",
        [s['periodo'] for s in fin_data['semanas']],
        [("Ventas", [s['ventas_brutas'] for s in fin_data['semanas']])],
        width=500,
        height=210,
    ))
    elementos.append(Spacer(1, 12))

    elementos.append(bar_chart(
        "Tickets emitidos por periodo",
        [s['periodo'] for s in fin_data['semanas']],
        [("Tickets", [s['tickets'] for s in fin_data['semanas']])],
        width=500,
        height=175,
    ))
    elementos.append(Spacer(1, 12))

    data_fin = [["Periodo", "Ventas cobradas", "Tickets", "Ticket promedio"]]
    for s in fin_data['semanas']:
        data_fin.append([s['periodo'], f"${s['ventas_brutas']:.2f}", str(s['tickets']), f"${s['ticket_promedio']:.2f}"])

    t_fin = styled_table(data_fin, col_widths=[130, 130, 100, 140], font_size=7)
    elementos.append(t_fin)
    elementos.append(Spacer(1, 30))

    elementos.append(bar_chart(
        "Top productos por unidades vendidas",
        [p['name'] for p in prod_data[:10]],
        [("Unidades", [p['units_sold'] for p in prod_data[:10]])],
        width=500,
        height=205,
    ))
    elementos.append(Spacer(1, 12))

    data_prod = [["Producto", "Categoría", "Unidades Vendidas", "Recaudación"]]
    for p in prod_data[:10]:
        data_prod.append([p['name'], p['category'], str(p['units_sold']), f"${p['revenue']:.2f}"])

    t_prod = styled_table(data_prod, col_widths=[150, 100, 100, 100], font_size=7)
    elementos.append(t_prod)

    doc.build(elementos, onFirstPage=page_footer, onLaterPages=page_footer)
    return FileResponse(file_path, media_type="application/pdf", headers={"Content-Disposition": "inline; filename=\"reporte_graficas.pdf\""})
