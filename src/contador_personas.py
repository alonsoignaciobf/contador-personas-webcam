"""E6: contador de personas completo. Al cerrar imprime un resumen y guarda un reporte PDF.

Uso tipico (prueba en una puerta):
    python src/contador_personas.py
    python src/contador_personas.py --linea 0,0.6,1,0.6 --sentidos entra,sale --intervalo 15
    python src/contador_personas.py --exportar          # ademas guarda un CSV para Excel
    python src/contador_personas.py --sin-pdf           # no genera el PDF

Se cierra con ESC, con la X de la ventana o con Ctrl+C en la terminal: en
todos los casos imprime el resumen y guarda el PDF en la carpeta reportes/.
El PDF y el CSV solo tienen horas y conteos. No se guardan imagenes ni video.
"""

import argparse
import sys
import time
from datetime import datetime
from pathlib import Path

import cv2
from ultralytics import YOLO

from e1_camara_fps import abrir_fuente, actualizar_fps, ventana_cerrada
from e3_seguimiento import dibujar_seguidas, seguir_personas
from e4_linea_conteo import dibujar_linea, parsear_sentidos
from e5_registro_panel import dibujar_panel
from linea import linea_desde_relativa, parsear_linea
from registro import RegistroEventos
from reporte_pdf import CARPETA_REPORTES, DatosSesion, generar_pdf, nombre_archivo

# --- Constantes ajustables ---
INDICE_CAMARA = 0
MODELO = "yolov8n.pt"
CONFIANZA_MINIMA = 0.4                  # valor de partida, NO medido: ajustar en la prueba real
LINEA_RELATIVA = "0.5,0,0.5,1"          # vertical al centro: sentido 1 = izquierda a derecha
NOMBRE_LINEA = "entrada"
SENTIDOS = "entra,sale"
INTERVALO_MINUTOS = 15                  # tamano de los intervalos del resumen y del PDF
ULTIMOS_CRUCES = 5
NOMBRE_VENTANA = "Contador de personas (ESC para salir)"
TECLA_ESC = 27


def crear_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Cuenta personas que cruzan una linea y guarda un reporte PDF al cerrar.")
    p.add_argument("--camara", type=int, default=INDICE_CAMARA, help="indice de la webcam")
    p.add_argument("--video", help="ruta a un video (en vez de la webcam)")
    p.add_argument("--modelo", default=MODELO, help="archivo del modelo YOLO")
    p.add_argument("--confianza", type=float, default=CONFIANZA_MINIMA, help="confianza minima (0 a 1)")
    p.add_argument("--linea", default=LINEA_RELATIVA, help="x1,y1,x2,y2 relativos (0 a 1)")
    p.add_argument("--nombre-linea", default=NOMBRE_LINEA, help="nombre de la linea en los eventos")
    p.add_argument("--sentidos", default=SENTIDOS, help="nombres de los sentidos: sentido1,sentido2")
    p.add_argument("--intervalo", type=int, default=INTERVALO_MINUTOS, help="minutos por intervalo del resumen")
    p.add_argument("--ultimos", type=int, default=ULTIMOS_CRUCES, help="cruces que muestra el panel")
    p.add_argument("--carpeta", default=CARPETA_REPORTES, help="carpeta donde se guardan PDF y CSV")
    p.add_argument("--exportar", action="store_true", help="ademas guarda un CSV (apagado por defecto)")
    p.add_argument("--sin-pdf", action="store_true", help="no genera el reporte PDF al cerrar")
    p.add_argument("--sin-ventana", action="store_true", help="no muestra ventana (salir con Ctrl+C)")
    return p


def guardar_resultados(registro: RegistroEventos, sesion: DatosSesion, args) -> None:
    """Imprime el resumen y guarda PDF/CSV segun las opciones."""
    print()
    print(registro.texto_resumen(args.intervalo))
    carpeta = Path(args.carpeta)
    if not args.sin_pdf:
        ruta = generar_pdf(registro, sesion, carpeta / nombre_archivo(sesion.inicio), args.intervalo)
        print(f"\nReporte PDF guardado en: {ruta}")
    if args.exportar:
        ruta = registro.exportar_csv(carpeta / nombre_archivo(sesion.inicio).replace(".pdf", ".csv"))
        print(f"CSV guardado en: {ruta}")


def main() -> int:
    args = crear_parser().parse_args()
    try:
        rel = parsear_linea(args.linea)
        sentidos = parsear_sentidos(args.sentidos)
        if args.intervalo < 1:
            raise ValueError("--intervalo debe ser al menos 1 minuto")
        cap = abrir_fuente(args.camara, args.video)
    except (ValueError, RuntimeError) as e:
        print(f"ERROR: {e}")
        return 1

    print(f"Cargando modelo {args.modelo} ...")
    modelo = YOLO(args.modelo)
    registro = RegistroEventos(sentidos)
    fuente = Path(args.video).name if args.video else f"webcam {args.camara}"
    inicio = datetime.now()
    linea = None
    fps, t_prev = 0.0, time.perf_counter()
    salida = "ESC para salir" if not args.sin_ventana else "Ctrl+C para salir"
    print(f"Contando desde las {inicio:%H:%M:%S}. {salida}.")
    try:
        while True:
            leido, frame = cap.read()
            if not leido:
                print("Fin del video o no llegan cuadros.")
                break
            if linea is None:
                alto, ancho = frame.shape[:2]
                linea = linea_desde_relativa(rel, ancho, alto, args.nombre_linea, sentidos)
            personas = seguir_personas(modelo, frame, args.confianza)
            for p in personas:
                cruce = linea.actualizar(p.id, p.centro)
                if cruce:
                    e = registro.agregar(cruce.id, cruce.linea, cruce.direccion)
                    print(f"{e.hora_texto}  id {e.id}  {e.direccion}  (total {linea.total})")
            fps, t_prev = actualizar_fps(fps, t_prev)
            if args.sin_ventana:
                continue
            dibujar_seguidas(frame, personas)
            dibujar_linea(frame, linea)
            dibujar_panel(frame, registro, linea, fps, args.ultimos)
            cv2.imshow(NOMBRE_VENTANA, frame)
            if (cv2.waitKey(1) & 0xFF) == TECLA_ESC or ventana_cerrada(NOMBRE_VENTANA):
                break
    except KeyboardInterrupt:
        print("\nInterrumpido con Ctrl+C.")
    finally:
        cap.release()
        if not args.sin_ventana:
            cv2.destroyAllWindows()
        sesion = DatosSesion(inicio, datetime.now(), fuente, args.nombre_linea, sentidos,
                             Path(args.modelo).name, args.confianza)
        guardar_resultados(registro, sesion, args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
