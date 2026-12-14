"""E5: registra entrada y salida de cada persona (solo en memoria) y muestra un panel en pantalla.

Uso:
    python src/e5_registro_panel.py
    python src/e5_registro_panel.py --linea 0,0.6,1,0.6 --ultimos 8
    python src/e5_registro_panel.py --video prueba.mp4

El panel muestra cuantos hay adentro, cuantos entraron y salieron, y las
ultimas personas con hora de entrada, de salida y demora. Un "sale" sin
"entra" previo se ignora. Al cerrar, los datos se pierden (el PDF es de E6).
No guarda imagenes ni video.
"""

import argparse
import sys
import time

import cv2
from ultralytics import YOLO

from e1_camara_fps import abrir_fuente, actualizar_fps, ventana_cerrada
from e3_seguimiento import dibujar_seguidas, seguir_personas
from e4_linea_conteo import dibujar_linea, parsear_sentidos
from linea import linea_desde_relativa, parsear_linea
from registro import RegistroPersonas

# --- Constantes ajustables ---
INDICE_CAMARA = 0
MODELO = "yolov8n.pt"
CONFIANZA_MINIMA = 0.4                  # valor de partida, NO medido
LINEA_RELATIVA = "0.5,0,0.5,1"
NOMBRE_LINEA = "entrada"
SENTIDOS = "entra,sale"
ULTIMAS_PERSONAS = 5                    # cuantas personas muestra el panel
NOMBRE_VENTANA = "E5 - Registro de cruces (ESC para salir)"
TECLA_ESC = 27
ANCHO_PANEL = 380                       # pixeles
COLOR_PANEL = (40, 40, 40)
COLOR_TEXTO = (255, 255, 255)


def dibujar_panel(frame, registro: RegistroPersonas, fps: float, n_ultimos: int,
                  fps_deteccion: float | None = None) -> None:
    """Panel semitransparente arriba a la izquierda. Texto sin tildes (putText no las dibuja)."""
    fps_txt = f"FPS {fps:.1f}" if fps_deteccion is None else f"FPS video {fps:.1f} | deteccion {fps_deteccion:.1f}"
    r = registro.resumen()
    renglones = [fps_txt, f"ADENTRO: {r.sin_salida}", f"Entraron {r.entraron} | Salieron {r.salieron}",
                 "Ultimos dorsales (entra > sale  demora):"]
    for v in registro.ultimas(n_ultimos):
        entrada, salida, demora = v.textos()
        salida = salida[:8] if v.salida else "adentro"        # sin milisegundos para que quepa
        renglones.append(f"  D{v.dorsal}  {entrada[:8]} > {salida}  {demora}".rstrip())
    if len(renglones) == 4:
        renglones.append("  (nadie todavia)")
    if r.sin_dorsal_entra or r.sin_dorsal_sale:
        renglones.append(f"Sin dorsal: entra {r.sin_dorsal_entra} | sale {r.sin_dorsal_sale}")

    alto_renglon = 22
    alto = 10 + alto_renglon * len(renglones)
    capa = frame.copy()
    cv2.rectangle(capa, (0, 0), (ANCHO_PANEL, alto), COLOR_PANEL, -1)
    cv2.addWeighted(capa, 0.6, frame, 0.4, 0, frame)
    for i, texto in enumerate(renglones):
        escala, grosor = (0.7, 2) if i == 1 else (0.5, 1)
        cv2.putText(frame, sin_tildes(texto), (8, 22 + i * alto_renglon),
                    cv2.FONT_HERSHEY_SIMPLEX, escala, COLOR_TEXTO, grosor)


def sin_tildes(texto: str) -> str:
    """putText de OpenCV no dibuja tildes ni ene: las reemplaza."""
    return texto.translate(str.maketrans("áéíóúÁÉÍÓÚñÑüÜ", "aeiouAEIOUnNuU"))


def main() -> int:
    parser = argparse.ArgumentParser(description="E5: entrada y salida de cada persona con panel en pantalla.")
    parser.add_argument("--camara", type=int, default=INDICE_CAMARA, help="indice de la webcam")
    parser.add_argument("--video", help="ruta a un video (en vez de la webcam)")
    parser.add_argument("--modelo", default=MODELO, help="archivo del modelo YOLO")
    parser.add_argument("--confianza", type=float, default=CONFIANZA_MINIMA, help="confianza minima (0 a 1)")
    parser.add_argument("--linea", default=LINEA_RELATIVA, help="x1,y1,x2,y2 relativos (0 a 1)")
    parser.add_argument("--sentidos", default=SENTIDOS, help="nombres de entrada y salida: entra,sale")
    parser.add_argument("--ultimos", type=int, default=ULTIMAS_PERSONAS, help="personas que muestra el panel")
    args = parser.parse_args()

    try:
        rel = parsear_linea(args.linea)
        sentidos = parsear_sentidos(args.sentidos)
        cap = abrir_fuente(args.camara, args.video)
    except (ValueError, RuntimeError) as e:
        print(f"ERROR: {e}")
        return 1

    print(f"Cargando modelo {args.modelo} ...")
    modelo = YOLO(args.modelo)
    registro = RegistroPersonas(sentidos)
    linea = None
    fps, t_prev = 0.0, time.perf_counter()
    print("Registrando entradas y salidas. Presiona ESC en la ventana para salir.")
    try:
        while True:
            leido, frame = cap.read()
            if not leido:
                print("Fin del video o no llegan cuadros.")
                break
            if linea is None:
                alto, ancho = frame.shape[:2]
                linea = linea_desde_relativa(rel, ancho, alto, NOMBRE_LINEA, sentidos)
            personas = seguir_personas(modelo, frame, args.confianza)
            for p in personas:
                cruce = linea.actualizar(p.id, p.centro)
                if cruce:
                    v = registro.agregar(cruce.id, cruce.direccion)
                    print(f"id {cruce.id}  {cruce.direccion}" + ("" if v else "  (ignorado)"))
            fps, t_prev = actualizar_fps(fps, t_prev)
            dibujar_seguidas(frame, personas)
            dibujar_linea(frame, linea)
            dibujar_panel(frame, registro, fps, args.ultimos)
            cv2.imshow(NOMBRE_VENTANA, frame)
            if (cv2.waitKey(1) & 0xFF) == TECLA_ESC or ventana_cerrada(NOMBRE_VENTANA):
                break
    finally:
        cap.release()
        cv2.destroyAllWindows()

    print(f"Personas registradas en memoria: {len(registro.visitas)} (se pierden al cerrar)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
