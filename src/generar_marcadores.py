"""Genera un PDF con marcadores ArUco para imprimir y pegar en el dorsal (prueba).

Uso:
    python src/generar_marcadores.py                       # marcadores 0 a 9, uno por hoja A4
    python src/generar_marcadores.py --desde 7 --cantidad 4 --por-hoja 2
    python src/generar_marcadores.py --lado-cm 12          # marcador mas grande (se lee de mas lejos)

Cada hoja lleva el numero del marcador en grande, para que una persona tambien
pueda leerlo. Para la prueba con marcador adelante y atras, imprimir dos copias
del mismo numero (--copias 2).

El PDF queda en marcadores/ (excluido del repositorio). Se imprime al 100 %
("tamano real", sin "ajustar a la pagina") y en papel blanco mate: el brillo
del papel fotografico o de una mica impide leer el marcador.
"""

import argparse
import sys
import tempfile
from pathlib import Path

import cv2
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.pdfgen import canvas

from dorsales import DICCIONARIO, imagen_marcador

# --- Constantes ajustables ---
CARPETA = "marcadores"
LADO_CM = 10.0          # lado del cuadro negro. Valor de partida, NO medido a que distancia se lee
DESDE = 0
CANTIDAD = 10
COPIAS = 1
POR_HOJA = 1            # 1 o 2 marcadores por hoja A4
PIXELES = 600           # resolucion de la imagen del marcador


def generar_pdf(ruta: Path, numeros: list[int], lado_cm: float, por_hoja: int, diccionario: str) -> Path:
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ancho, alto = A4
    c = canvas.Canvas(str(ruta), pagesize=A4)
    c.setTitle("Marcadores de prueba para dorsal")
    lado = lado_cm * cm
    with tempfile.TemporaryDirectory() as tmp:
        for k, numero in enumerate(numeros):
            puesto = k % por_hoja
            if k and puesto == 0:
                c.showPage()
            img = Path(tmp) / f"m{numero}.png"            # temporal, se borra al terminar
            cv2.imwrite(str(img), imagen_marcador(numero, PIXELES, diccionario, borde=0))
            alto_puesto = alto / por_hoja
            y0 = alto - alto_puesto * (puesto + 1)
            x = (ancho - lado) / 2
            y = y0 + (alto_puesto - lado) / 2 + 0.6 * cm
            c.drawImage(str(img), x, y, lado, lado)
            c.setFont("Helvetica-Bold", 28)
            c.drawCentredString(ancho / 2, y - 1.4 * cm, str(numero))
            c.setFont("Helvetica", 8)
            c.drawCentredString(ancho / 2, y0 + 0.6 * cm,
                                f"Marcador de prueba {diccionario} - imprimir al 100 % - dejar el margen blanco")
    c.save()
    return ruta


def main() -> int:
    p = argparse.ArgumentParser(description="Genera marcadores ArUco imprimibles para pruebas de dorsal.")
    p.add_argument("--desde", type=int, default=DESDE, help="primer numero de marcador")
    p.add_argument("--cantidad", type=int, default=CANTIDAD, help="cuantos marcadores distintos")
    p.add_argument("--copias", type=int, default=COPIAS, help="copias de cada uno (2 = adelante y atras)")
    p.add_argument("--lado-cm", type=float, default=LADO_CM, help="lado del marcador en cm")
    p.add_argument("--por-hoja", type=int, choices=[1, 2], default=POR_HOJA, help="marcadores por hoja A4")
    p.add_argument("--diccionario", default=DICCIONARIO, help="diccionario ArUco (ej. DICT_4X4_250)")
    p.add_argument("--salida", default=None, help="archivo PDF de salida")
    args = p.parse_args()

    try:
        import cv2.aruco  # noqa: F401
        dic = cv2.aruco.getPredefinedDictionary(getattr(cv2.aruco, args.diccionario))
    except AttributeError:
        print(f"ERROR: diccionario desconocido: {args.diccionario}")
        return 1
    maximo = dic.bytesList.shape[0]
    hasta = args.desde + args.cantidad
    if args.desde < 0 or args.cantidad < 1 or hasta > maximo:
        print(f"ERROR: {args.diccionario} tiene marcadores del 0 al {maximo - 1}")
        return 1
    if not 2 <= args.lado_cm <= 18:
        print("ERROR: --lado-cm debe estar entre 2 y 18 (cabe en una hoja A4)")
        return 1
    if args.por_hoja == 2 and args.lado_cm > 11:
        print("ERROR: con 2 por hoja el lado maximo es 11 cm")
        return 1

    numeros = [n for n in range(args.desde, hasta) for _ in range(args.copias)]
    salida = args.salida or f"{CARPETA}/marcadores_{args.desde}_a_{hasta - 1}.pdf"
    ruta = generar_pdf(Path(salida), numeros, args.lado_cm, args.por_hoja, args.diccionario)
    print(f"PDF con {len(numeros)} marcadores guardado en {ruta}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
