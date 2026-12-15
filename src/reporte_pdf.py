"""Genera un reporte PDF de la sesion: quien entro, quien salio, a que hora y cuanto se demoro.

Solo datos, sin imagenes de camara. Tablas en blanco y negro.
"""

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from registro import RegistroPersonas, hora_ms

# --- Constantes ajustables ---
CARPETA_REPORTES = "reportes"            # esta en .gitignore
TITULO = "Reporte de entradas y salidas"


@dataclass
class DatosSesion:
    inicio: datetime
    fin: datetime
    fuente: str                          # ej. "webcam 0" o el nombre del video (sin ruta)
    notas: list[str] = field(default_factory=list)


def nombre_archivo(inicio: datetime) -> str:
    return f"reporte_{inicio:%Y-%m-%d_%H-%M-%S}.pdf"


def duracion_texto(inicio: datetime, fin: datetime) -> str:
    seg = int((fin - inicio).total_seconds())
    return f"{seg // 3600} h {seg % 3600 // 60} min {seg % 60} s"


def _tabla(filas, anchos=None, cols_derecha=()):
    """Tabla en blanco y negro: encabezado en negrita y bordes negros finos."""
    t = Table(filas, colWidths=anchos, repeatRows=1, hAlign="LEFT")
    t.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
        ("LINEBELOW", (0, 0), (-1, 0), 1, colors.black),
    ] + [("ALIGN", (c, 1), (c, -1), "RIGHT") for c in cols_derecha]))
    return t


def _pie_de_pagina(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.drawString(2 * cm, 1.2 * cm, "Sin imágenes ni video: solo horas de entrada y salida.")
    canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"Página {doc.page}")
    canvas.restoreState()


def generar_pdf(registro: RegistroPersonas, sesion: DatosSesion, ruta: Path) -> Path:
    """Escribe el PDF en 'ruta' y la devuelve."""
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    estilos = getSampleStyleSheet()
    estilos["Heading2"].keepWithNext = True     # que un titulo no quede solo al final de una pagina
    r = registro.resumen()
    h = [Paragraph(TITULO, estilos["Title"])]
    for nota in sesion.notas:
        h.append(Paragraph(f"<b>{nota}</b>", estilos["Normal"]))
    h.append(Spacer(1, 0.3 * cm))

    datos = [["Dato", "Valor"],
             ["Fecha", f"{sesion.inicio:%d-%m-%Y}"],
             ["Inicio de la sesión", hora_ms(sesion.inicio)],
             ["Fin de la sesión", hora_ms(sesion.fin)],
             ["Duración", duracion_texto(sesion.inicio, sesion.fin)],
             ["Fuente de video", sesion.fuente]]
    h += [Paragraph("Datos de la sesión", estilos["Heading2"]), _tabla(datos, [5 * cm, 11 * cm])]

    h.append(Paragraph("Entradas y salidas por dorsal", estilos["Heading2"]))
    h.append(Paragraph(f"Entraron: {r.entraron} &nbsp;&nbsp; Salieron: {r.salieron} &nbsp;&nbsp; "
                       f"Sin salida: {r.sin_salida}", estilos["Normal"]))
    if r.sin_dorsal_entra or r.sin_dorsal_sale:
        h.append(Paragraph(f"Cruces sin dorsal leído (no registrados): entra {r.sin_dorsal_entra}, "
                           f"sale {r.sin_dorsal_sale}", estilos["Normal"]))
    h.append(Spacer(1, 0.2 * cm))
    if registro.visitas:
        filas = [["N°", "Dorsal", "Entrada", "Salida", "Demora"]]
        filas += [[i, v.dorsal, *v.textos()] for i, v in enumerate(registro.visitas, 1)]
        h.append(_tabla(filas, [1.3 * cm, 2.8 * cm, 3.6 * cm, 3.6 * cm, 3.0 * cm], (0, 4)))
        h.append(Spacer(1, 0.2 * cm))
        h.append(Paragraph("Una fila por dorsal: primera entrada y última salida. Demora en "
                           "horas:minutos:segundos,décimas. \"Sin salida\": entró y no se registró su "
                           "salida antes de cerrar."
                           + (" <b>*</b> Hora estimada con el marcador (la persona no se registró sola al "
                              "cruzar, p. ej. en un grupo): revisar." if registro.estimadas else ""),
                           estilos["Italic"]))
    else:
        h.append(Paragraph("Ningún dorsal entró en esta sesión.", estilos["Normal"]))

    h.append(Spacer(1, 0.4 * cm))
    h.append(Paragraph("El registro es automático (detección y seguimiento por software) y no ha sido "
                       "validado contra un registro manual en este lugar.", estilos["Italic"]))

    doc = SimpleDocTemplate(str(ruta), pagesize=A4, title=TITULO,
                            leftMargin=2 * cm, rightMargin=2 * cm, topMargin=2 * cm, bottomMargin=2 * cm)
    doc.build(h, onFirstPage=_pie_de_pagina, onLaterPages=_pie_de_pagina)
    return ruta
