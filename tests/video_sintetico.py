"""Genera un video sintetico para probar el contador sin webcam.

Recorta personas de las imagenes de ejemplo que trae ultralytics (bus.jpg y
zidane.jpg) y las mueve sobre un fondo liso:
  - persona A cruza de izquierda a derecha  -> 1 cruce sentido 1 ("entra")
  - persona B cruza de derecha a izquierda  -> 1 cruce sentido 2 ("sale")
  - persona C llega a la linea y se devuelve -> 0 cruces
  - persona D cruza de izquierda a derecha  -> 1 cruce sentido 1
Esperado con la linea por defecto (vertical al centro): 3 cruces (2 entra, 1 sale).

Con --ida-vuelta hay una sola persona que entra y despues sale sin dejar de
verse (camina hasta cerca del borde derecho y vuelve): 2 cruces (1 entra, 1 sale).

Con --cerca las personas salen grandes y cortadas abajo, como pasa con la
webcam de un notebook sobre una mesa (la caja de la persona toca el borde
inferior). Se esperan los mismos 3 cruces.

Con --marcadores cada persona lleva un marcador ArUco en el pecho (A=7, B=12,
C=3, D=25; con --ida-vuelta, A=7). El marcador se TAPA cuando la persona esta
cerca de la linea (como si otro corredor lo cubriera justo al cruzar): el
dorsal se tiene que haber leido antes y quedar pegado al id.
Esperado: cruces con dorsal 7 (entra), 12 (sale) y 25 (entra).

Con --vuelve hay una sola persona (A, marcador 7) que entra, SALE DE LA IMAGEN por
la derecha y, 2 s despues, vuelve y cruza de salida. Al volver su marcador esta
tapado hasta despues de cruzar (solo se ve en la mitad izquierda): el id es nuevo y
al cruzar todavia no tiene dorsal. Esperado al cerrar: 1 fila, dorsal 7, con entrada
y salida (en vivo la salida se ignora; se une por dorsal al cerrar).

Con --grupo las 4 personas (A=7, B=12, C=3, D=25) cruzan JUNTAS de izquierda a
derecha, apretadas (cada una se tapa en parte con la de al lado), como un grupo
llegando a la meta. Los marcadores se ven a ratos (los tapa quien va adelante).
Esperado: 4 entradas, una por dorsal, con horas de cruce de menos a mas segun el
orden del grupo (A, B, C, D: la primera es la que va mas a la derecha).

Con --grupo-frente el mismo grupo viene DE FRENTE hacia la camara (bajando en la
imagen), lado a lado y en parte superpuestas, como con la camara mirando a los
corredores que llegan. Usar con una linea horizontal que se cruza hacia abajo:
    --linea 1,0.6,0,0.6   (asi bajar = "entra")
Esperado: 4 entradas (orden A=7, C=3, B=12, D=25: las de mas adelante primero).

Uso:
    python tests/video_sintetico.py --salida video_sintetico.mp4
    python tests/video_sintetico.py --cerca --salida video_cerca.mp4
    python tests/video_sintetico.py --ida-vuelta --salida video_ida_vuelta.mp4
    python tests/video_sintetico.py --marcadores --salida video_marcadores.mp4
El .mp4 esta en .gitignore.
"""

import argparse
import sys
from pathlib import Path

import cv2
import numpy as np
import ultralytics

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from dorsales import DICCIONARIO, imagen_marcador  # noqa: E402

# --- Constantes ajustables ---
ANCHO, ALTO = 640, 480
FPS = 15
SEGUNDOS = 14
ALTO_PERSONA = 260              # pixeles
ALTO_PERSONA_CERCA = 520        # con --cerca: mas alta que el cuadro, se corta abajo
BAJA_CERCA = 130                # con --cerca: cuantos pixeles quedan bajo el borde inferior
COLOR_FONDO = (170, 175, 180)   # BGR
MARCADORES = (7, 12, 3, 25)     # con --marcadores: numero de A, B, C y D
LADO_MARCADOR = 0.12            # lado del marcador como fraccion del alto de la persona
ALTURA_MARCADOR = 0.62          # centro del marcador: fraccion del alto, medida desde los pies
SEPARACION_GRUPO = 55           # con --grupo: pixeles entre los centros de dos personas seguidas
TAPADO_CERCA_LINEA = 90         # pixeles: a menos de esto de la linea (x=320) el marcador no se ve


def recortes_personas(alto_persona: int = ALTO_PERSONA) -> list[np.ndarray]:
    """Recortes fijos (x1, y1, x2, y2) de personas en las imagenes de ejemplo."""
    assets = Path(ultralytics.__file__).parent / "assets"
    bus = cv2.imread(str(assets / "bus.jpg"))
    zidane = cv2.imread(str(assets / "zidane.jpg"))
    cajas = [(bus, (50, 400, 245, 905)), (bus, (222, 405, 344, 857)),
             (bus, (669, 392, 809, 877)), (zidane, (747, 41, 1141, 712))]
    recortes = []
    for img, (x1, y1, x2, y2) in cajas:
        r = img[y1:y2, x1:x2]
        escala = alto_persona / r.shape[0]
        recortes.append(cv2.resize(r, (int(r.shape[1] * escala), alto_persona)))
    return recortes


def pegar(frame, recorte, cx: float, y_base: int) -> None:
    """Pega el recorte centrado en cx, recortando lo que quede fuera del cuadro."""
    h, w = recorte.shape[:2]
    x1 = int(cx - w / 2)
    y1 = y_base - h
    fx1, fx2 = max(x1, 0), min(x1 + w, ANCHO)
    fy1, fy2 = max(y1, 0), min(y1 + h, ALTO)
    if fx1 >= fx2 or fy1 >= fy2:
        return
    frame[fy1:fy2, fx1:fx2] = recorte[fy1 - y1:fy2 - y1, fx1 - x1:fx2 - x1]


def pegar_marcador(frame, numero: int, cx: float, y_base: int, alto_persona: int) -> None:
    """Pega el marcador (con su borde blanco) en el pecho de la persona."""
    lado = int(alto_persona * LADO_MARCADOR)
    m = cv2.cvtColor(imagen_marcador(numero, lado, DICCIONARIO), cv2.COLOR_GRAY2BGR)
    centro_y = y_base - ALTURA_MARCADOR * alto_persona
    pegar(frame, m, cx, int(centro_y + m.shape[0] / 2))


def posicion(t: float, t0: float, t1: float, x0: float, x1: float) -> float | None:
    """Interpolacion lineal entre t0 y t1; None fuera de ese tramo."""
    if t < t0 or t > t1:
        return None
    return x0 + (x1 - x0) * (t - t0) / (t1 - t0)


def main() -> int:
    parser = argparse.ArgumentParser(description="Genera un video sintetico de personas cruzando.")
    parser.add_argument("--salida", default="video_sintetico.mp4", help="archivo .mp4 de salida")
    parser.add_argument("--cerca", action="store_true",
                        help="personas grandes y cortadas abajo, como con la webcam de un notebook")
    parser.add_argument("--ida-vuelta", action="store_true",
                        help="una persona entra y luego sale sin dejar de verse (2 cruces)")
    parser.add_argument("--grupo-frente", action="store_true",
                        help="4 personas con marcador vienen de frente, lado a lado (usar linea horizontal)")
    parser.add_argument("--grupo", action="store_true",
                        help="4 personas con marcador cruzan juntas y apretadas (grupo)")
    parser.add_argument("--separacion", type=int, default=SEPARACION_GRUPO,
                        help="con --grupo: pixeles entre una persona y la siguiente")
    parser.add_argument("--vuelve", action="store_true",
                        help="una persona con marcador entra, sale de la imagen y vuelve a cruzar (tapada)")
    parser.add_argument("--marcadores", action="store_true",
                        help="cada persona lleva un marcador ArUco en el pecho, tapado cerca de la linea")
    args = parser.parse_args()

    a, b, c, d = recortes_personas(ALTO_PERSONA_CERCA if args.cerca else ALTO_PERSONA)
    bajar = BAJA_CERCA if args.cerca else 0         # cuanto queda bajo el borde inferior
    fuera = 200 if args.cerca else 80               # partir y terminar fuera del cuadro
    escritor = cv2.VideoWriter(args.salida, cv2.VideoWriter_fourcc(*"mp4v"), FPS, (ANCHO, ALTO))
    for i in range(FPS * SEGUNDOS):
        t = i / FPS
        frame = np.full((ALTO, ANCHO, 3), COLOR_FONDO, np.uint8)
        cv2.rectangle(frame, (0, 420), (ANCHO, ALTO), (120, 120, 120), -1)  # "piso"
        # C: va hasta cerca de la linea y vuelve (no debe contar)
        if args.grupo_frente:
            y = posicion(t, 0.5, 8.5, 150, 700)
            adelanto = (40, 0, 20, -20)                  # A va mas adelante, luego C, B y D
            tramos = [] if y is None else sorted(
                [(r, 170 + k * 100, int(y + adelanto[k]), MARCADORES[k]) for k, r in enumerate((a, b, c, d))],
                key=lambda tr: tr[2])                    # se dibuja primero el que va mas atras
        elif args.grupo:
            base = posicion(t, 0.5, 8.5, -fuera, ANCHO + fuera + 3 * args.separacion)
            tramos = [] if base is None else [
                (r, base - k * args.separacion, 430 + bajar + (k % 2) * 12, MARCADORES[k])
                for k, r in enumerate((a, b, c, d))][::-1]          # se dibuja primero el de atras
        elif args.vuelve:
            xa = posicion(t, 0.5, 4.5, -fuera, ANCHO + fuera) or posicion(t, 6.5, 10.5, ANCHO + fuera, -fuera)
            tramos = [(a, xa, 430 + bajar, MARCADORES[0])]
        elif args.ida_vuelta:
            # A entra (va hasta x=520 sin salir de la imagen) y despues vuelve y sale por la izquierda
            xa = posicion(t, 0.5, 4.5, -fuera, 520) or posicion(t, 4.5, 6.0, 520, 520) \
                or posicion(t, 6.0, 10.0, 520, -fuera)
            tramos = [(a, xa, 430 + bajar, MARCADORES[0])]
        else:
            tramos = None
        xc = posicion(t, 0.0, 3.0, -60, 270) or posicion(t, 3.0, 6.0, 270, -60)
        tramos = tramos if tramos is not None else [(a, posicion(t, 0.5, 5.0, -fuera, ANCHO + fuera), 430 + bajar, MARCADORES[0]),
                  (b, posicion(t, 5.5, 9.5, ANCHO + fuera, -fuera), 440 + bajar, MARCADORES[1]),
                  (c, xc, 425 + bajar, MARCADORES[2]),
                  (d, posicion(t, 9.5, 13.5, -fuera, ANCHO + fuera), 435 + bajar, MARCADORES[3])]
        for recorte, x, y_base, numero in tramos:
            if x is not None:
                pegar(frame, recorte, x, y_base)
                if args.grupo or args.grupo_frente:
                    visible = True                # en el grupo los tapan las demas personas
                elif args.vuelve:
                    visible = x < ANCHO / 2 - TAPADO_CERCA_LINEA
                else:
                    visible = abs(x - ANCHO / 2) > TAPADO_CERCA_LINEA
                if (args.marcadores or args.vuelve or args.grupo or args.grupo_frente) and visible:
                    pegar_marcador(frame, numero, x, y_base, recorte.shape[0])
        escritor.write(frame)
    escritor.release()
    print(f"Video sintetico guardado en {args.salida} ({SEGUNDOS} s a {FPS} FPS)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
