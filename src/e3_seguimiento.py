"""E3: sigue a cada persona entre cuadros y le asigna un numero de id (ByteTrack).

Uso:
    python src/e3_seguimiento.py
    python src/e3_seguimiento.py --video prueba.mp4

Cada persona mantiene su id mientras el seguidor no la pierda. Si sale de
cuadro o queda tapada mucho rato, al volver puede recibir un id nuevo.
No guarda imagenes ni video.
"""

import argparse
import sys
import time
from dataclasses import dataclass

import cv2
from ultralytics import YOLO

from e1_camara_fps import abrir_fuente, actualizar_fps, ventana_cerrada

# --- Constantes ajustables ---
INDICE_CAMARA = 0
MODELO = "yolov8n.pt"
CLASE_PERSONA = 0
CONFIANZA_MINIMA = 0.4         # valor de partida, NO medido
SEGUIDOR = "bytetrack.yaml"    # configuracion de ByteTrack incluida en ultralytics
NOMBRE_VENTANA = "E3 - Seguimiento con id (ESC para salir)"
TECLA_ESC = 27


@dataclass
class PersonaSeguida:
    id: int
    x1: int
    y1: int
    x2: int
    y2: int
    confianza: float
    marcadores: tuple[int, ...] = ()   # numeros de marcador ArUco vistos en su caja (dorsales.py)

    @property
    def centro(self) -> tuple[float, float]:
        return ((self.x1 + self.x2) / 2, (self.y1 + self.y2) / 2)


def seguir_personas(modelo: YOLO, frame, confianza: float, seguidor: str = SEGUIDOR,
                    tamano: int | None = None) -> list[PersonaSeguida]:
    """Detecta y sigue personas. Solo devuelve las que ya tienen id asignado.
    tamano: lado de la imagen que usa el modelo (ej. 320). Mas chico = mas rapido pero
    detecta peor a las personas lejanas. None = el del modelo (640)."""
    opciones = {"imgsz": tamano} if tamano else {}
    resultado = modelo.track(frame, persist=True, classes=[CLASE_PERSONA], conf=confianza,
                             tracker=seguidor, verbose=False, **opciones)[0]
    cajas = resultado.boxes
    if cajas is None or cajas.id is None:
        return []
    personas = []
    for caja, id_, conf in zip(cajas.xyxy.tolist(), cajas.id.int().tolist(), cajas.conf.tolist()):
        x1, y1, x2, y2 = map(int, caja)
        personas.append(PersonaSeguida(id_, x1, y1, x2, y2, conf))
    return personas


def color_id(id_: int) -> tuple[int, int, int]:
    """Color estable por id, para distinguir personas en pantalla."""
    return ((id_ * 67) % 256, (id_ * 151) % 256, (id_ * 223 + 80) % 256)


def dibujar_seguidas(frame, personas: list[PersonaSeguida], mostrar_id: bool = True) -> None:
    """Caja y centro de cada persona; con mostrar_id=False no escribe el id (el contador
    muestra el dorsal en su lugar)."""
    for p in personas:
        color = color_id(p.id) if mostrar_id else (0, 200, 0)    # sin id: todas del mismo color
        cv2.rectangle(frame, (p.x1, p.y1), (p.x2, p.y2), color, 2)
        cx, cy = map(int, p.centro)
        cv2.circle(frame, (cx, cy), 4, color, -1)
        if mostrar_id:
            cv2.putText(frame, f"id {p.id}", (p.x1, max(p.y1 - 6, 12)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)


def main() -> int:
    parser = argparse.ArgumentParser(description="E3: sigue personas y les asigna un id.")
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

    print("Siguiendo personas. Presiona ESC en la ventana para salir.")
    ids_vistos: set[int] = set()
    fps, t_prev = 0.0, time.perf_counter()
    try:
        while True:
            leido, frame = cap.read()
            if not leido:
                print("Fin del video o no llegan cuadros.")
                break
            personas = seguir_personas(modelo, frame, args.confianza)
            ids_vistos.update(p.id for p in personas)
            fps, t_prev = actualizar_fps(fps, t_prev)
            dibujar_seguidas(frame, personas)
            cv2.putText(frame, f"FPS: {fps:.1f}  En cuadro: {len(personas)}  Ids vistos: {len(ids_vistos)}",
                        (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            cv2.imshow(NOMBRE_VENTANA, frame)
            if (cv2.waitKey(1) & 0xFF) == TECLA_ESC or ventana_cerrada(NOMBRE_VENTANA):
                break
    finally:
        cap.release()
        cv2.destroyAllWindows()

    print(f"Ids distintos vistos: {len(ids_vistos)} (no es un conteo: una misma persona puede recibir mas de un id)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
