"""Genera un reporte PDF con los cruces de una sesion: solo datos, sin imagenes de camara.

Contenido: datos de la sesion, totales por sentido, tabla y grafico por
intervalo de tiempo y el detalle de cada cruce con su hora.
"""

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.charts.legends import Legend
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from registro import INTERVALO_MINUTOS, RegistroEventos, hora_ms

# --- Constantes ajustables ---
CARPETA_REPORTES = "reportes"            # esta en .gitignore
TITULO = "Reporte de conteo de personas"
COLORES_SENTIDOS = [colors.HexColor("#2a6fdb"), colors.HexColor("#e07a1f"),
                    colors.HexColor("#3a9d5d"), colors.HexColor("#9b59b6")]
MAX_INTERVALOS_GRAFICO = 48              # sobre esto el grafico se omite (queda la tabla)


@dataclass
class DatosSesion:
    inicio: datetime
    fin: datetime
    fuente: str                          # ej. "webcam 0" o el nombre del video (sin ruta)
    linea: str
    sentidos: tuple[str, str]
    modelo: str = ""
    confianza: float | None = None
    tamano: int | None = None            # lado de la imagen que uso el modelo
    notas: list[str] = field(default_factory=list)


def nombre_archivo(inicio: datetime) -> str:
    return f"reporte_{inicio:%Y-%m-%d_%H-%M-%S}.pdf"


def duracion_texto(inicio: datetime, fin: datetime) -> str:
    seg = int((fin - inicio).total_seconds())
    return f"{seg // 3600} h {seg % 3600 // 60} min {seg % 60} s"


def _tabla(filas, anchos=None, cols_derecha=()):
    """Tabla con encabezado; las columnas en cols_derecha (numeros) se alinean a la derecha."""
    t = Table(filas, colWidths=anchos, repeatRows=1, hAlign="LEFT")
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#33415c")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#eef1f6")]),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#b8c0cc")),
    ] + [("ALIGN", (c, 1), (c, -1), "RIGHT") for c in cols_derecha]))
    return t


def _grafico(resumen, direcciones):
    filas = resumen.por_intervalo
    dibujo = Drawing(17 * cm, 7 * cm)
    barras = VerticalBarChart()
    barras.x, barras.y, barras.width, barras.height = 1.2 * cm, 1.4 * cm, 13 * cm, 5 * cm
    barras.data = [[c[d] for _, _, c in filas] for d in direcciones]
    barras.categoryAxis.style = "stacked"
    barras.categoryAxis.categoryNames = [f"{ini:%H:%M}" for ini, _, _ in filas]
    barras.categoryAxis.labels.angle = 45 if len(filas) > 8 else 0
    barras.categoryAxis.labels.boxAnchor = "ne" if len(filas) > 8 else "n"
    barras.categoryAxis.labels.fontSize = 7
    maximo = max((sum(c.values()) for _, _, c in filas), default=1)
    barras.valueAxis.valueMin = 0
    barras.valueAxis.valueMax = max(maximo, 1)
    barras.valueAxis.valueStep = max(1, -(-maximo // 5))
    barras.valueAxis.labels.fontSize = 7
    for i in range(len(direcciones)):
        barras.bars[i].fillColor = COLORES_SENTIDOS[i % len(COLORES_SENTIDOS)]
        barras.bars[i].strokeColor = None
    leyenda = Legend()
    leyenda.x, leyenda.y = 14.6 * cm, 5.8 * cm
    leyenda.fontSize = 8
    leyenda.colorNamePairs = [(COLORES_SENTIDOS[i % len(COLORES_SENTIDOS)], d) for i, d in enumerate(direcciones)]
    dibujo.add(barras)
    dibujo.add(leyenda)
    return dibujo


def _pie_de_pagina(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.grey)
    canvas.drawString(2 * cm, 1.2 * cm, "Sin imágenes ni video: solo horas y conteos.")
    canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"Página {doc.page}")
    canvas.restoreState()


def generar_pdf(registro: RegistroEventos, sesion: DatosSesion, ruta: Path,
                minutos: int = INTERVALO_MINUTOS) -> Path:
    """Escribe el PDF en 'ruta' y la devuelve."""
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    estilos = getSampleStyleSheet()
    estilos["Heading2"].keepWithNext = True     # que un titulo no quede solo al final de una pagina
    r = registro.resumen(minutos)
    direcciones = list(r.por_direccion)
    h = []

    h.append(Paragraph(TITULO, estilos["Title"]))
    for nota in sesion.notas:
        h.append(Paragraph(f"<b>{nota}</b>", estilos["Normal"]))
    h.append(Spacer(1, 0.3 * cm))

    datos = [["Dato", "Valor"],
             ["Fecha", f"{sesion.inicio:%d-%m-%Y}"],
             ["Inicio de la sesión", hora_ms(sesion.inicio)],
             ["Fin de la sesión", hora_ms(sesion.fin)],
             ["Duración", duracion_texto(sesion.inicio, sesion.fin)],
             ["Fuente de video", sesion.fuente],
             ["Línea", sesion.linea],
             ["Sentidos", f"{sesion.sentidos[0]} (flecha) / {sesion.sentidos[1]}"]]
    if sesion.modelo:
        datos.append(["Modelo", sesion.modelo])
    if sesion.tamano:
        datos.append(["Tamaño de imagen del modelo", f"{sesion.tamano} px"])
    if sesion.confianza is not None:
        datos.append(["Confianza mínima", f"{sesion.confianza:.2f}".replace(".", ",")])
    h += [Paragraph("Datos de la sesión", estilos["Heading2"]), _tabla(datos, [5 * cm, 11 * cm])]

    totales = [["Sentido", "Cruces"]] + [[d, n] for d, n in r.por_direccion.items()] + [["TOTAL", r.total]]
    h += [Paragraph("Resumen", estilos["Heading2"]), _tabla(totales, [5 * cm, 3 * cm], (1,))]
    if r.primer_cruce:
        h.append(Spacer(1, 0.2 * cm))
        h.append(Paragraph(f"Primer cruce: {hora_ms(r.primer_cruce)} &nbsp;&nbsp; "
                           f"Último cruce: {hora_ms(r.ultimo_cruce)}", estilos["Normal"]))

    h.append(Paragraph(f"Cruces por intervalo de {minutos} minutos", estilos["Heading2"]))
    if r.por_intervalo:
        filas = [["Intervalo"] + direcciones + ["Total"]]
        for ini, fin, c in r.por_intervalo:
            filas.append([f"{ini:%H:%M} - {fin:%H:%M}"] + [c[d] for d in direcciones] + [sum(c.values())])
        h.append(_tabla(filas, None, range(1, len(direcciones) + 2)))
        h.append(Paragraph("Solo se listan los intervalos con al menos un cruce.", estilos["Italic"]))
        if len(r.por_intervalo) <= MAX_INTERVALOS_GRAFICO:
            h.append(_grafico(r, direcciones))
    else:
        h.append(Paragraph("No se registraron cruces en esta sesión.", estilos["Normal"]))

    h.append(Paragraph("Detalle de cruces", estilos["Heading2"]))
    if registro.eventos:
        filas = [["N°", "Hora", "Id", "Sentido", "Línea"]]
        filas += [[i, e.hora_texto, e.id, e.direccion, e.linea] for i, e in enumerate(registro.eventos, 1)]
        h.append(_tabla(filas, [1.5 * cm, 3.5 * cm, 2 * cm, 3.5 * cm, 3.5 * cm], (0, 2)))
    else:
        h.append(Paragraph("(sin cruces)", estilos["Normal"]))

    h.append(Spacer(1, 0.4 * cm))
    h.append(Paragraph("El conteo es automático (detección y seguimiento por software) y no ha sido "
                       "validado contra un conteo manual en este lugar.", estilos["Italic"]))

    doc = SimpleDocTemplate(str(ruta), pagesize=A4, title=TITULO,
                            leftMargin=2 * cm, rightMargin=2 * cm, topMargin=2 * cm, bottomMargin=2 * cm)
    doc.build(h, onFirstPage=_pie_de_pagina, onLaterPages=_pie_de_pagina)
    return ruta
