"""Componentes visuales reutilizables para los reportes Coffee-Code."""

import datetime
from pathlib import Path

from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.charts.legends import Legend
from reportlab.graphics.charts.piecharts import Pie
from reportlab.graphics.shapes import Drawing, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Image, Paragraph, Spacer, Table, TableStyle


BRAND_DARK = colors.HexColor("#352728")
BRAND_PRIMARY = colors.HexColor("#90694A")
BRAND_SECONDARY = colors.HexColor("#3F7665")
BRAND_GOLD = colors.HexColor("#C58A32")
BRAND_ROSE = colors.HexColor("#B18475")
BRAND_MINT = colors.HexColor("#ABC2BA")
BRAND_LIGHT = colors.HexColor("#F8F4F0")
BRAND_BORDER = colors.HexColor("#E6DDD5")
BRAND_MUTED = colors.HexColor("#756A6B")
CHART_COLORS = [BRAND_PRIMARY, BRAND_SECONDARY, BRAND_GOLD, BRAND_ROSE, BRAND_MINT]
LOGO_PATH = Path(__file__).resolve().parent / "assets" / "logo.png"


def period_label(start_date=None, end_date=None, periodo=None):
    if periodo:
        labels = {
            "ESTEMES": "Mes actual",
            "SEMANAL": "Últimos 7 días",
            "ULTIMOSTRINTA": "Últimos 30 días",
            "ANUAL": "Año actual",
        }
        return labels.get(str(periodo).upper(), str(periodo))
    if start_date and end_date:
        return f"Del {start_date} al {end_date}"
    if start_date:
        return f"Desde {start_date}"
    if end_date:
        return f"Hasta {end_date}"
    return "Todos los registros"


def report_header(title, subtitle="Reporte Coffee-Code"):
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "CoffeeTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=18,
        leading=21,
        textColor=BRAND_DARK,
        alignment=TA_LEFT,
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "CoffeeSubtitle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8,
        leading=12,
        textColor=BRAND_MUTED,
        alignment=TA_LEFT,
    )
    logo = Image(str(LOGO_PATH), width=52, height=52) if LOGO_PATH.exists() else ""
    generated = datetime.datetime.now().strftime("Generado el %d/%m/%Y · %H:%M")
    copy = [
        Paragraph(title, title_style),
        Paragraph(f"{subtitle}<br/><font color='#A2958F'>{generated}</font>", subtitle_style),
    ]
    header = Table([[logo, copy, Paragraph("COFFEE-CODE", subtitle_style)]], colWidths=[64, 370, 112])
    header.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (-1, 0), (-1, 0), "RIGHT"),
        ("LINEBELOW", (0, 0), (-1, 0), 1.2, BRAND_PRIMARY),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
    ]))
    return [header, Spacer(1, 14)]


def kpi_cards(items, width=540):
    styles = getSampleStyleSheet()
    label_style = ParagraphStyle("KpiLabel", parent=styles["Normal"], fontSize=6.5, leading=9, textColor=BRAND_MUTED, fontName="Helvetica-Bold")
    value_style = ParagraphStyle("KpiValue", parent=styles["Normal"], fontSize=13, leading=16, textColor=BRAND_DARK, fontName="Helvetica-Bold")
    cells = []
    for label, value in items:
        cells.append([Paragraph(str(label).upper(), label_style), Paragraph(str(value), value_style)])
    table = Table([cells], colWidths=[width / max(len(cells), 1)])
    commands = [
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("BACKGROUND", (0, 0), (-1, -1), BRAND_LIGHT),
        ("BOX", (0, 0), (-1, -1), .6, BRAND_BORDER),
        ("INNERGRID", (0, 0), (-1, -1), .6, BRAND_BORDER),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ("RIGHTPADDING", (0, 0), (-1, -1), 12),
        ("TOPPADDING", (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
    ]
    table.setStyle(TableStyle(commands))
    return table


def styled_table(data, col_widths=None, font_size=7.5, repeat_rows=1):
    table = Table(data, colWidths=col_widths, repeatRows=repeat_rows, hAlign="LEFT")
    commands = [
        ("BACKGROUND", (0, 0), (-1, 0), BRAND_DARK),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), font_size),
        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("FONTSIZE", (0, 1), (-1, -1), font_size),
        ("TEXTCOLOR", (0, 1), (-1, -1), BRAND_DARK),
        ("GRID", (0, 0), (-1, -1), .35, BRAND_BORDER),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BRAND_LIGHT]),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]
    table.setStyle(TableStyle(commands))
    return table


def bar_chart(title, labels, series, width=540, height=220):
    clean_labels = [str(label)[:18] for label in labels] or ["Sin datos"]
    clean_series = []
    for name, values in series:
        numeric = [float(value or 0) for value in values]
        clean_series.append((str(name), numeric or [0]))
    if not clean_series:
        clean_series = [("Sin datos", [0])]

    drawing = Drawing(width, height)
    drawing.add(String(0, height - 14, title, fontName="Helvetica-Bold", fontSize=10, fillColor=BRAND_DARK))
    chart = VerticalBarChart()
    chart.x = 44
    chart.y = 38
    chart.width = width - 62
    chart.height = height - 75
    chart.data = [tuple(values) for _, values in clean_series]
    chart.categoryAxis.categoryNames = clean_labels
    chart.categoryAxis.labels.fontName = "Helvetica"
    chart.categoryAxis.labels.fontSize = 6.5
    chart.categoryAxis.labels.angle = 0
    chart.valueAxis.labels.fontName = "Helvetica"
    chart.valueAxis.labels.fontSize = 6.5
    all_values = [value for _, values in clean_series for value in values]
    minimum = min(all_values + [0])
    maximum = max(all_values + [1])
    chart.valueAxis.valueMin = minimum if minimum < 0 else 0
    chart.valueAxis.valueMax = maximum * 1.18 if maximum > 0 else 1
    span = chart.valueAxis.valueMax - chart.valueAxis.valueMin
    chart.valueAxis.valueStep = max(span / 5, .01)
    chart.barSpacing = 2
    chart.groupSpacing = 9
    chart.strokeColor = BRAND_BORDER
    for index in range(len(clean_series)):
        chart.bars[index].fillColor = CHART_COLORS[index % len(CHART_COLORS)]
        chart.bars[index].strokeColor = None
    drawing.add(chart)

    legend = Legend()
    legend.x = 44
    legend.y = 12
    legend.dx = 7
    legend.dy = 7
    legend.fontName = "Helvetica"
    legend.fontSize = 6.5
    legend.columnMaximum = 1
    legend.colorNamePairs = [(CHART_COLORS[index % len(CHART_COLORS)], name) for index, (name, _) in enumerate(clean_series)]
    drawing.add(legend)
    return drawing


def pie_chart(title, labels, values, width=260, height=220):
    numeric_values = [float(value or 0) for value in values]
    clean_labels = [str(label)[:22] for label in labels]
    if not clean_labels or not any(numeric_values):
        clean_labels = ["Sin datos"]
        numeric_values = [1]

    drawing = Drawing(width, height)
    drawing.add(String(0, height - 14, title, fontName="Helvetica-Bold", fontSize=10, fillColor=BRAND_DARK))
    pie = Pie()
    pie.x = 8
    pie.y = 38
    pie.width = 135
    pie.height = 135
    pie.data = numeric_values
    pie.labels = None
    pie.sideLabels = False
    pie.slices.strokeColor = colors.white
    pie.slices.strokeWidth = 1.5
    for index in range(len(numeric_values)):
        pie.slices[index].fillColor = CHART_COLORS[index % len(CHART_COLORS)]
    drawing.add(pie)

    legend = Legend()
    legend.x = 150
    legend.y = 155
    legend.dx = 7
    legend.dy = 7
    legend.deltay = 12
    legend.fontName = "Helvetica"
    legend.fontSize = 6.5
    legend.colorNamePairs = [(CHART_COLORS[index % len(CHART_COLORS)], label) for index, label in enumerate(clean_labels)]
    drawing.add(legend)
    return drawing


def page_footer(canvas, doc):
    canvas.saveState()
    canvas.setStrokeColor(BRAND_BORDER)
    canvas.setLineWidth(.5)
    canvas.line(doc.leftMargin, 24, doc.pagesize[0] - doc.rightMargin, 24)
    canvas.setFont("Helvetica", 6.5)
    canvas.setFillColor(BRAND_MUTED)
    canvas.drawString(doc.leftMargin, 13, "Coffee-Code · Reporte confidencial de uso administrativo")
    canvas.drawRightString(doc.pagesize[0] - doc.rightMargin, 13, f"Página {doc.page}")
    canvas.restoreState()
