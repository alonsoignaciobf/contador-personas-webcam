"""PDF de resultados de carrera (E8): una tabla por distancia y la lista de revision.

Tablas en blanco y negro, sin imagenes. Usa la misma tabla que reporte_pdf.py.
"""

from datetime import datetime
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from cruces_csv import hora_texto, tiempo_texto
from reporte_pdf import _tabla as tabla_bn
from tiempos_carrera import Resultado

# --- Constantes ajustables ---
TITULO = "Resultados de carrera"
MAX_SIN_LLEGADA = 60            # dorsales sin llegada que se listan en el PDF


def _pie(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.drawString(2 * cm, 1.2 * cm, "Tiempos automáticos (cámara + marcador en el dorsal). "
                                         "Resultados provisorios hasta revisar la lista final.")
    canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"Página {doc.page}")
    canvas.restoreState()


def generar_pdf_tiempos(r: Resultado, disparos: dict[str, float], ruta: Path, notas: list[str] = ()) -> Path:
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    est = getSampleStyleSheet()
    est["Heading2"].keepWithNext = True
    h = [Paragraph(TITULO, est["Title"])]
    for nota in notas:
        h.append(Paragraph(f"<b>{nota}</b>", est["Normal"]))
    h.append(Paragraph(f"Generado: {datetime.now():%d-%m-%Y %H:%M}. Disparo: "
                       + ", ".join(f"{d} {hora_texto(t)}" for d, t in sorted(disparos.items())), est["Normal"]))
    for d in r.distancias():
        h += [Paragraph(f"Clasificación {d}", est["Heading2"])]
        filas = [["Pos.", "Dorsal", "Categoría", "Pos. cat.", "Llegada", "Tiempo", "Neto", "Estado"]]
        for x in r.clasificados(d):
            filas.append([x.posicion, x.dorsal, x.inscrito.categoria, x.pos_categoria, hora_texto(x.hora),
                          tiempo_texto(x.tiempo), tiempo_texto(x.neto) if x.neto is not None else "", x.estado])
        anchos = [1.1 * cm, 1.5 * cm, 2.5 * cm, 1.6 * cm, 2.6 * cm, 2.0 * cm, 2.0 * cm, 2.3 * cm]
        if not r.hay_neto:                          # sin camara de salida no se muestra la columna
            filas = [f[:6] + f[7:] for f in filas]
            anchos = anchos[:6] + [3.0 * cm]
        h.append(tabla_bn(filas, anchos, (0, 1, 3, 5, 6) if r.hay_neto else (0, 1, 3, 5)))
    if not r.distancias():
        h.append(Paragraph("Nadie clasificado.", est["Normal"]))
    h.append(Spacer(1, 0.3 * cm))
    h.append(Paragraph("Tiempo: desde el disparo de su distancia, en horas:minutos:segundos,décimas. "
                       + ("Neto: desde que cruzó la línea de salida. " if r.hay_neto else "")
                       + "\"Hora estimada\": llegada sin cruce registrado, estimada por orden entre sus vecinos.",
                       est["Italic"]))
    rev = r.revision()
    h.append(Paragraph(f"Para revisar a mano ({len(rev)})", est["Heading2"]))
    if rev:
        filas = [["Fila CSV", "Hora", "Dorsal", "Motivo"]]
        filas += [[x.linea, hora_texto(x.hora) if x.hora is not None else "", x.dorsal, x.motivo or x.estado]
                  for x in rev]
        h.append(tabla_bn(filas, [1.8 * cm, 2.8 * cm, 1.8 * cm, 9.2 * cm], (0,)))
    else:
        h.append(Paragraph("Nada pendiente.", est["Normal"]))
    if r.sin_llegada:
        h.append(Paragraph(f"Inscritos sin llegada registrada ({len(r.sin_llegada)})", est["Heading2"]))
        dorsales = ", ".join(i.dorsal for i in r.sin_llegada[:MAX_SIN_LLEGADA])
        h.append(Paragraph(dorsales + (" ..." if len(r.sin_llegada) > MAX_SIN_LLEGADA else ""), est["Normal"]))
    doc = SimpleDocTemplate(str(ruta), pagesize=A4, title=TITULO, leftMargin=2 * cm, rightMargin=2 * cm,
                            topMargin=2 * cm, bottomMargin=2 * cm)
    doc.build(h, onFirstPage=_pie, onLaterPages=_pie)
    return ruta
