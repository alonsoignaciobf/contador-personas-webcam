"""E6: contador de personas completo. Al cerrar imprime un resumen y guarda un reporte PDF.

Uso tipico (prueba en una puerta):
    python src/contador_personas.py
    python src/contador_personas.py --linea 0,0.6,1,0.6 --sentidos entra,sale --intervalo 15
    python src/contador_personas.py --exportar          # ademas guarda un CSV para Excel
    python src/contador_personas.py --sin-pdf           # no genera el PDF
    python src/contador_personas.py --tamano 416        # detecta mejor de lejos, pero mas lento
    python src/contador_personas.py --margen 0.08       # franja de tolerancia mas ancha junto a la linea
    python src/contador_personas.py --video prueba.mp4 --tiempo-real   # el video se comporta como la webcam

Velocidad: la ventana se muestra fluida y la deteccion corre en otro hilo con
el cuadro mas reciente. El panel muestra ambos FPS ("video" y "deteccion").
Con el seguidor "simple" (por defecto) los cruces se siguen contando aunque
la deteccion vaya lenta, mientras la persona no avance entre dos detecciones
mas de ~0.8 veces su altura en la imagen.

Se cierra con ESC, con la X de la ventana o con Ctrl+C en la terminal: en
todos los casos imprime el resumen y guarda el PDF en la carpeta reportes/.
El PDF y el CSV solo tienen horas y conteos. No se guardan imagenes ni video.
"""

import argparse
import itertools
import sys
import time
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
from ultralytics import YOLO

from e1_camara_fps import abrir_fuente, actualizar_fps, ventana_cerrada
from e2_detectar_personas import detectar_personas
from e3_seguimiento import PersonaSeguida, dibujar_seguidas, seguir_personas
from e4_linea_conteo import dibujar_linea, parsear_sentidos
from e5_registro_panel import dibujar_panel
from hilo_deteccion import DetectorEnHilo
from linea import MARGEN_RELATIVO, linea_desde_relativa, parsear_linea
from reasociar import ReasociadorIds
from registro import RegistroEventos
from reporte_pdf import CARPETA_REPORTES, DatosSesion, generar_pdf, nombre_archivo

# --- Constantes ajustables ---
INDICE_CAMARA = 0
MODELO = "yolov8n.pt"
CONFIANZA_MINIMA = 0.4                  # valor de partida, NO medido: ajustar en la prueba real
TAMANO_MODELO = 320                     # lado de la imagen para YOLO: 320 es ~2-3 veces mas rapido
                                        # que 640, pero ve peor a personas lejanas (no medido aqui)
SEGUIDOR = "simple"                     # "simple" (aguanta pocos FPS) o "bytetrack" (mejor con muchos FPS)
LINEA_RELATIVA = "0.5,0,0.5,1"          # vertical al centro: sentido 1 = izquierda a derecha
NOMBRE_LINEA = "entrada"
SENTIDOS = "entra,sale"
INTERVALO_MINUTOS = 15                  # tamano de los intervalos del resumen y del PDF
ULTIMOS_CRUCES = 5
NOMBRE_VENTANA = "Contador de personas (ESC para salir)"
TECLA_ESC = 27


_ids_temporales = itertools.count(1)


def detectar_simple(modelo, frame, confianza: float, tamano: int) -> list[PersonaSeguida]:
    """Solo deteccion (E2): cada persona sale con un id temporal unico. El id real
    lo pone despues ReasociadorIds uniendo por cercania con la deteccion anterior."""
    personas = detectar_personas(modelo, frame, confianza, tamano)
    return [PersonaSeguida(next(_ids_temporales), x1, y1, x2, y2, c) for x1, y1, x2, y2, c in personas]


def precalentar(modelo, cap, confianza: float, tamano: int) -> None:
    """Hace una deteccion de prueba con un cuadro negro ANTES de empezar a contar.
    La primera deteccion de YOLO tarda varios segundos (en este PC 6 a 8 s); si se hace
    con la camara ya andando, quien pasa en esos segundos no se ve y no se cuenta."""
    ancho = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)) or 640
    alto = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) or 480
    print("Preparando el modelo (la primera deteccion tarda unos segundos) ...")
    t0 = time.perf_counter()
    detectar_personas(modelo, np.zeros((alto, ancho, 3), np.uint8), confianza, tamano)
    print(f"Modelo listo en {time.perf_counter() - t0:.1f} s.")


def crear_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Cuenta personas que cruzan una linea y guarda un reporte PDF al cerrar.")
    p.add_argument("--camara", type=int, default=INDICE_CAMARA, help="indice de la webcam")
    p.add_argument("--video", help="ruta a un video (en vez de la webcam)")
    p.add_argument("--tiempo-real", action="store_true",
                   help="con --video: reproduce a su velocidad real y salta cuadros como con la webcam")
    p.add_argument("--modelo", default=MODELO, help="archivo del modelo YOLO")
    p.add_argument("--confianza", type=float, default=CONFIANZA_MINIMA, help="confianza minima (0 a 1)")
    p.add_argument("--tamano", type=int, default=TAMANO_MODELO,
                   help="lado de la imagen para el modelo (multiplo de 32: 320, 416, 640)")
    p.add_argument("--seguidor", choices=["simple", "bytetrack"], default=SEGUIDOR,
                   help="simple: une por cercania (recomendado con pocos FPS); bytetrack: el de ultralytics")
    p.add_argument("--linea", default=LINEA_RELATIVA, help="x1,y1,x2,y2 relativos (0 a 1)")
    p.add_argument("--margen", type=float, default=MARGEN_RELATIVO,
                   help="franja de tolerancia a cada lado de la linea, fraccion del lado menor de la imagen "
                        "(subir si cuenta de mas a quien se mueve sobre la linea)")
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
        if not 0 <= args.margen < 0.5:
            raise ValueError("--margen debe estar entre 0 y 0.5")
        if args.tamano < 32 or args.tamano % 32:
            raise ValueError("--tamano debe ser multiplo de 32 (ej. 320, 416, 640)")
        cap = abrir_fuente(args.camara, args.video)
    except (ValueError, RuntimeError) as e:
        print(f"ERROR: {e}")
        return 1

    print(f"Cargando modelo {args.modelo} ...")
    modelo = YOLO(args.modelo)
    precalentar(modelo, cap, args.confianza, args.tamano)
    registro = RegistroEventos(sentidos)
    fuente = Path(args.video).name if args.video else f"webcam {args.camara}"
    inicio = datetime.now()
    linea = None
    personas = []
    reasociador = ReasociadorIds()           # mantiene el id si el seguidor lo pierde
    fps, t_prev = 0.0, time.perf_counter()
    fps_video = (cap.get(cv2.CAP_PROP_FPS) or 30.0) if args.video else 0.0
    t_inicio, n_cuadro = time.perf_counter(), 0
    if args.seguidor == "bytetrack":
        detector = DetectorEnHilo(lambda f: seguir_personas(modelo, f, args.confianza, tamano=args.tamano))
    else:
        detector = DetectorEnHilo(lambda f: detectar_simple(modelo, f, args.confianza, args.tamano))
    salida = "ESC para salir" if not args.sin_ventana else "Ctrl+C para salir"
    print(f"Contando desde las {inicio:%H:%M:%S}. {salida}.")
    try:
        while True:
            leido, frame = cap.read()
            if not leido:
                print("Fin del video o no llegan cuadros.")
                break
            hora_cuadro = datetime.now()
            if linea is None:
                alto, ancho = frame.shape[:2]
                linea = linea_desde_relativa(rel, ancho, alto, args.nombre_linea, sentidos, args.margen)
            detector.enviar(frame.copy(), hora_cuadro)
            if args.video and args.tiempo_real:
                n_cuadro += 1                # espera hasta la hora del cuadro, como una camara
                time.sleep(max(0.0, t_inicio + n_cuadro / fps_video - time.perf_counter()))
            elif args.video:
                detector.esperar_libre()     # con un video se procesan todos los cuadros
            nuevo = detector.tomar_resultado()
            if nuevo:
                personas, hora_detectada = nuevo
                personas = reasociador.actualizar(personas, (ancho, alto))
                for p in personas:
                    cruce = linea.actualizar(p.id, p.centro)
                    if cruce:
                        e = registro.agregar(cruce.id, cruce.linea, cruce.direccion, hora_detectada)
                        print(f"{e.hora_texto}  id {e.id}  {e.direccion}  (total {linea.total})")
            fps, t_prev = actualizar_fps(fps, t_prev)
            if args.sin_ventana:
                continue
            dibujar_seguidas(frame, personas)
            dibujar_linea(frame, linea)
            dibujar_panel(frame, registro, linea, fps, args.ultimos, detector.fps)
            cv2.imshow(NOMBRE_VENTANA, frame)
            if (cv2.waitKey(1) & 0xFF) == TECLA_ESC or ventana_cerrada(NOMBRE_VENTANA):
                break
    except KeyboardInterrupt:
        print("\nInterrumpido con Ctrl+C.")
    except RuntimeError as e:
        print(f"ERROR: {e}")
    finally:
        detector.detener()
        cap.release()
        if not args.sin_ventana:
            cv2.destroyAllWindows()
        sesion = DatosSesion(inicio, datetime.now(), fuente, args.nombre_linea, sentidos,
                             Path(args.modelo).name, args.confianza, args.tamano)
        guardar_resultados(registro, sesion, args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
