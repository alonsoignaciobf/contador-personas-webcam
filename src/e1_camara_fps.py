"""E1: abre la webcam (o un video), muestra los FPS y sale con ESC.

Uso:
    python src/e1_camara_fps.py                  # webcam 0
    python src/e1_camara_fps.py --camara 1       # otra webcam
    python src/e1_camara_fps.py --video prueba.mp4

No guarda imagenes ni video: solo muestra los cuadros en pantalla.
"""

import argparse
import sys
import time

import cv2

# --- Constantes ajustables ---
INDICE_CAMARA = 0              # webcam integrada del notebook
NOMBRE_VENTANA = "E1 - Camara y FPS (ESC para salir)"
TECLA_ESC = 27
SUAVIZADO_FPS = 0.9            # 0..1: mas alto = FPS mas estable pero reacciona mas lento
COLOR_TEXTO = (0, 255, 0)      # BGR (verde)


def abrir_fuente(camara: int, video: str | None) -> cv2.VideoCapture:
    """Abre un archivo de video si se indica; si no, la webcam."""
    fuente = video if video else camara
    cap = cv2.VideoCapture(fuente)
    if not cap.isOpened():
        raise RuntimeError(f"No se pudo abrir la fuente de video: {fuente}")
    return cap


def actualizar_fps(fps_prev: float, t_prev: float) -> tuple[float, float]:
    """Calcula los FPS instantaneos y los suaviza con un promedio movil exponencial."""
    t_actual = time.perf_counter()
    dt = t_actual - t_prev
    fps_inst = 1.0 / dt if dt > 0 else 0.0
    fps = fps_inst if fps_prev == 0 else SUAVIZADO_FPS * fps_prev + (1 - SUAVIZADO_FPS) * fps_inst
    return fps, t_actual


def ventana_cerrada(nombre: str) -> bool:
    """True si el usuario cerro la ventana con la X."""
    try:
        return cv2.getWindowProperty(nombre, cv2.WND_PROP_VISIBLE) < 1
    except cv2.error:
        return True


def main() -> int:
    parser = argparse.ArgumentParser(description="E1: muestra la webcam con FPS.")
    parser.add_argument("--camara", type=int, default=INDICE_CAMARA, help="indice de la webcam")
    parser.add_argument("--video", help="ruta a un video (en vez de la webcam)")
    args = parser.parse_args()

    try:
        cap = abrir_fuente(args.camara, args.video)
    except RuntimeError as e:
        print(f"ERROR: {e}")
        return 1

    print("Mostrando video. Presiona ESC en la ventana para salir.")
    fps, t_prev, cuadros = 0.0, time.perf_counter(), 0
    try:
        while True:
            leido, frame = cap.read()
            if not leido:
                print("Fin del video o no llegan cuadros.")
                break
            cuadros += 1
            fps, t_prev = actualizar_fps(fps, t_prev)
            alto, ancho = frame.shape[:2]
            cv2.putText(frame, f"FPS: {fps:.1f}  {ancho}x{alto}", (10, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, COLOR_TEXTO, 2)
            cv2.imshow(NOMBRE_VENTANA, frame)
            if (cv2.waitKey(1) & 0xFF) == TECLA_ESC or ventana_cerrada(NOMBRE_VENTANA):
                break
    finally:
        cap.release()
        cv2.destroyAllWindows()

    print(f"Cuadros mostrados: {cuadros}. FPS final aprox.: {fps:.1f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
