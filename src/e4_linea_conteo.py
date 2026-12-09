"""E4: cuenta las personas que cruzan una linea virtual e indica el sentido.

Uso:
    python src/e4_linea_conteo.py                          # linea vertical al centro
    python src/e4_linea_conteo.py --linea 0,0.6,1,0.6      # linea horizontal al 60% de alto
    python src/e4_linea_conteo.py --sentidos sale,entra    # invierte los nombres
    python src/e4_linea_conteo.py --video prueba.mp4

La linea se da en coordenadas relativas (0 a 1): x1,y1,x2,y2. La flecha
dibujada en la linea apunta hacia el primer sentido de --sentidos.
Cuenta cada cruce (entrar y salir son 2), con una franja de tolerancia junto a la
linea para no contar a quien se mueve encima de ella. No guarda imagenes ni video.
"""

import argparse
import sys
import time

import cv2
from ultralytics import YOLO

from e1_camara_fps import abrir_fuente, actualizar_fps, ventana_cerrada
from e3_seguimiento import dibujar_seguidas, seguir_personas
from linea import LineaVirtual, linea_desde_relativa, normal_sentido_1, parsear_linea

# --- Constantes ajustables ---
INDICE_CAMARA = 0
MODELO = "yolov8n.pt"
CONFIANZA_MINIMA = 0.4                  # valor de partida, NO medido
LINEA_RELATIVA = "0.5,0,0.5,1"          # vertical al centro: sentido 1 = izquierda a derecha
NOMBRE_LINEA = "entrada"
SENTIDOS = "entra,sale"
NOMBRE_VENTANA = "E4 - Linea virtual y conteo (ESC para salir)"
TECLA_ESC = 27
COLOR_LINEA = (255, 0, 255)             # BGR (magenta)
LARGO_FLECHA = 40                       # pixeles


def dibujar_linea(frame, linea: LineaVirtual) -> None:
    """Dibuja la linea y una flecha que indica el sentido 1."""
    p1 = tuple(map(int, linea.p1))
    p2 = tuple(map(int, linea.p2))
    cv2.line(frame, p1, p2, COLOR_LINEA, 2)
    mx, my = (linea.p1[0] + linea.p2[0]) / 2, (linea.p1[1] + linea.p2[1]) / 2
    nx, ny = normal_sentido_1(linea.p1, linea.p2)
    punta = (int(mx + nx * LARGO_FLECHA), int(my + ny * LARGO_FLECHA))
    cv2.arrowedLine(frame, (int(mx), int(my)), punta, COLOR_LINEA, 2, tipLength=0.3)
    cv2.putText(frame, linea.sentidos[0], (punta[0] + 5, punta[1]),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, COLOR_LINEA, 2)


def parsear_sentidos(texto: str) -> tuple[str, str]:
    partes = [p.strip() for p in texto.split(",")]
    if len(partes) != 2 or not all(partes):
        raise ValueError("--sentidos debe ser dos nombres separados por coma, ej: entra,sale")
    return partes[0], partes[1]


def main() -> int:
    parser = argparse.ArgumentParser(description="E4: conteo de personas que cruzan una linea.")
    parser.add_argument("--camara", type=int, default=INDICE_CAMARA, help="indice de la webcam")
    parser.add_argument("--video", help="ruta a un video (en vez de la webcam)")
    parser.add_argument("--modelo", default=MODELO, help="archivo del modelo YOLO")
    parser.add_argument("--confianza", type=float, default=CONFIANZA_MINIMA, help="confianza minima (0 a 1)")
    parser.add_argument("--linea", default=LINEA_RELATIVA, help="x1,y1,x2,y2 relativos (0 a 1)")
    parser.add_argument("--sentidos", default=SENTIDOS, help="nombres de los sentidos: sentido1,sentido2")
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
    linea = None
    conteo = {sentidos[0]: 0, sentidos[1]: 0}
    fps, t_prev = 0.0, time.perf_counter()
    print("Contando. Presiona ESC en la ventana para salir.")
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
                    conteo[cruce.direccion] += 1
                    print(f"Cruce: id {cruce.id} -> {cruce.direccion}")
            fps, t_prev = actualizar_fps(fps, t_prev)
            dibujar_seguidas(frame, personas)
            dibujar_linea(frame, linea)
            texto = f"FPS {fps:.1f} | Total {linea.total} | {sentidos[0]} {conteo[sentidos[0]]} | {sentidos[1]} {conteo[sentidos[1]]}"
            cv2.putText(frame, texto, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            cv2.imshow(NOMBRE_VENTANA, frame)
            if (cv2.waitKey(1) & 0xFF) == TECLA_ESC or ventana_cerrada(NOMBRE_VENTANA):
                break
    finally:
        cap.release()
        cv2.destroyAllWindows()

    print(f"Total de cruces: {sum(conteo.values())} ({sentidos[0]}: {conteo[sentidos[0]]}, {sentidos[1]}: {conteo[sentidos[1]]})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
