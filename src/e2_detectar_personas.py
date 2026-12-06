"""E2: detecta personas con YOLOv8n y dibuja cada cuadro con su confianza.

Uso:
    python src/e2_detectar_personas.py
    python src/e2_detectar_personas.py --confianza 0.5
    python src/e2_detectar_personas.py --video prueba.mp4

La primera vez ultralytics descarga el modelo yolov8n.pt (unos 6 MB) en la
carpeta actual. El modelo esta en .gitignore y no se sube al repositorio.
No guarda imagenes ni video.
"""

import argparse
import sys
import time

import cv2
from ultralytics import YOLO

from e1_camara_fps import abrir_fuente, actualizar_fps, ventana_cerrada

# --- Constantes ajustables ---
INDICE_CAMARA = 0
MODELO = "yolov8n.pt"          # modelo liviano, corre en CPU
CLASE_PERSONA = 0              # en COCO la clase 0 es "person"
CONFIANZA_MINIMA = 0.4         # valor de partida, NO medido: ajustar en la prueba real
NOMBRE_VENTANA = "E2 - Deteccion de personas (ESC para salir)"
TECLA_ESC = 27
COLOR_CAJA = (0, 200, 255)     # BGR (naranjo)


def detectar_personas(modelo: YOLO, frame, confianza: float,
                      tamano: int | None = None) -> list[tuple[int, int, int, int, float]]:
    """Devuelve una lista de (x1, y1, x2, y2, confianza) de las personas detectadas.
    tamano: lado de la imagen para el modelo (None = 640, el del modelo)."""
    opciones = {"imgsz": tamano} if tamano else {}
    resultado = modelo.predict(frame, classes=[CLASE_PERSONA], conf=confianza, verbose=False, **opciones)[0]
    personas = []
    for caja, conf in zip(resultado.boxes.xyxy.tolist(), resultado.boxes.conf.tolist()):
        x1, y1, x2, y2 = map(int, caja)
        personas.append((x1, y1, x2, y2, conf))
    return personas


def dibujar_personas(frame, personas) -> None:
    for x1, y1, x2, y2, conf in personas:
        cv2.rectangle(frame, (x1, y1), (x2, y2), COLOR_CAJA, 2)
        cv2.putText(frame, f"persona {conf:.2f}", (x1, max(y1 - 6, 12)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, COLOR_CAJA, 2)


def main() -> int:
    parser = argparse.ArgumentParser(description="E2: detecta personas con YOLOv8n.")
    parser.add_argument("--camara", type=int, default=INDICE_CAMARA, help="indice de la webcam")
    parser.add_argument("--video", help="ruta a un video (en vez de la webcam)")
    parser.add_argument("--modelo", default=MODELO, help="archivo del modelo YOLO")
    parser.add_argument("--confianza", type=float, default=CONFIANZA_MINIMA, help="confianza minima (0 a 1)")
    args = parser.parse_args()

    print(f"Cargando modelo {args.modelo} ...")
    modelo = YOLO(args.modelo)
    try:
        cap = abrir_fuente(args.camara, args.video)
    except RuntimeError as e:
        print(f"ERROR: {e}")
        return 1

    print("Detectando personas. Presiona ESC en la ventana para salir.")
    fps, t_prev = 0.0, time.perf_counter()
    try:
        while True:
            leido, frame = cap.read()
            if not leido:
                print("Fin del video o no llegan cuadros.")
                break
            personas = detectar_personas(modelo, frame, args.confianza)
            fps, t_prev = actualizar_fps(fps, t_prev)
            dibujar_personas(frame, personas)
            cv2.putText(frame, f"FPS: {fps:.1f}  Personas: {len(personas)}", (10, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
            cv2.imshow(NOMBRE_VENTANA, frame)
            if (cv2.waitKey(1) & 0xFF) == TECLA_ESC or ventana_cerrada(NOMBRE_VENTANA):
                break
    finally:
        cap.release()
        cv2.destroyAllWindows()
    return 0


if __name__ == "__main__":
    sys.exit(main())
