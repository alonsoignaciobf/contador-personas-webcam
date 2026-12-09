"""Mantiene el mismo id cuando el seguidor pierde a una persona y le da uno nuevo.

Problema: si la deteccion va lenta (pocos FPS), entre dos detecciones una
persona puede moverse mas que el ancho de su propia caja. ByteTrack compara
cajas por superposicion, asi que la pierde y le asigna un id nuevo en cada
deteccion. Con ids que cambian, la linea nunca ve el "antes y despues" de
un mismo id y el cruce no se cuenta.

Solucion: si aparece un id nuevo cerca de donde deberia estar (segun su ultima
velocidad) alguien que se perdio hace muy poco,
se considera la misma persona y se le devuelve el id anterior (id estable).
Ademas, ByteTrack no muestra a una persona nueva hasta verla en dos
detecciones seguidas que se superpongan; con muy pocos FPS eso puede no pasar
nunca. Por eso el contador usa por defecto el "seguidor simple": detecciones
de YOLO + esta clase, que une por cercania del centro.
Es logica pura y se prueba con datos sinteticos en tests/test_reasociar.py.
"""

from dataclasses import dataclass, replace

# --- Constantes ajustables (valores de partida, NO medidos con personas reales) ---
MAX_DETECCIONES_PERDIDO = 5    # cuantas detecciones puede faltar alguien y seguir "reconocible"
MAX_SALTO_RELATIVO = 0.8       # distancia maxima del centro, como fraccion del alto de la caja
MARGEN_BORDE = 8               # pixeles: si al perderse la caja tocaba un borde hacia el que iba, salio del cuadro


@dataclass
class _Rastro:
    centro: tuple[float, float]
    deteccion: int             # numero de la ultima deteccion en que se vio
    bordes: frozenset[str] = frozenset()   # bordes de la imagen que tocaba su caja ("izq", "der", "arr", "aba")
    velocidad: tuple[float, float] = (0.0, 0.0)   # pixeles por deteccion (ultimo desplazamiento)

    def salio_del_cuadro(self) -> bool:
        """True si al perderse iba saliendo por un borde que tocaba su caja.
        Tocar el borde de abajo mientras camina de lado (lo normal con la webcam de un
        notebook: la persona sale cortada abajo) NO cuenta como salir."""
        vx, vy = self.velocidad
        if ("izq" in self.bordes and vx <= 0) or ("der" in self.bordes and vx >= 0):
            return True
        vertical = abs(vy) > abs(vx)
        return vertical and (("arr" in self.bordes and vy < 0) or ("aba" in self.bordes and vy > 0))

    def prediccion(self, n: int) -> tuple[float, float]:
        """Donde deberia estar en la deteccion n si sigue moviendose igual."""
        pasos = n - self.deteccion
        return (self.centro[0] + self.velocidad[0] * pasos, self.centro[1] + self.velocidad[1] * pasos)


def bordes_tocados(p, tamano_cuadro: tuple[int, int] | None, margen: int = MARGEN_BORDE) -> frozenset[str]:
    """Bordes de la imagen que toca la caja de la persona."""
    if tamano_cuadro is None:
        return frozenset()
    ancho, alto = tamano_cuadro
    bordes = {"izq": p.x1 <= margen, "der": p.x2 >= ancho - margen,
              "arr": p.y1 <= margen, "aba": p.y2 >= alto - margen}
    return frozenset(b for b, toca in bordes.items() if toca)


def toca_borde(p, tamano_cuadro: tuple[int, int] | None, margen: int = MARGEN_BORDE) -> bool:
    return bool(bordes_tocados(p, tamano_cuadro, margen))


class ReasociadorIds:
    """Entrega ids estables (1, 2, 3, ...). Sirve de dos formas:
    - sobre ByteTrack: si el seguidor cambia el id de alguien, se le devuelve el anterior;
    - solo, como seguidor simple: con detecciones sin id (cada una con un id temporal unico),
      une cada deteccion con la persona perdida mas cercana."""

    def __init__(self, max_perdido: int = MAX_DETECCIONES_PERDIDO, max_salto: float = MAX_SALTO_RELATIVO):
        self.max_perdido = max_perdido
        self.max_salto = max_salto
        self._n = 0                                  # contador de detecciones procesadas
        self._siguiente = 1                          # proximo id estable libre
        self._estable: dict[int, int] = {}           # id del seguidor -> id estable
        self._rastros: dict[int, _Rastro] = {}       # id estable -> ultima posicion

    def actualizar(self, personas: list, tamano_cuadro: tuple[int, int] | None = None) -> list:
        """Recibe las personas de una deteccion (con .id, .centro, .x1, .y1, .x2, .y2) y las
        devuelve con el id estable. Llamar una vez por cada deteccion, aunque venga vacia.
        tamano_cuadro = (ancho, alto): si se da, quien se PIERDE saliendo por un borde se da por
        salido del cuadro y no se une con alguien que entra por ahi mismo. Quien se vio en la
        deteccion anterior siempre se puede unir, aunque su caja toque un borde."""
        self._n += 1
        usados: set[int] = set()
        asignado: dict[int, int] = {}                # indice en 'personas' -> id estable
        # 1) ids del seguidor que ya conocemos
        for i, p in enumerate(personas):
            sid = self._estable.get(p.id)
            if sid is not None and sid not in usados:
                asignado[i] = sid
                usados.add(sid)
        # 2) el resto: se une con la persona perdida mas cercana (las parejas mas cercanas primero)
        parejas = []
        for i, p in enumerate(personas):
            if i in asignado:
                continue
            limite = self.max_salto * max(p.y2 - p.y1, 1)
            for sid, r in self._rastros.items():
                if sid in usados:
                    continue
                perdido = r.deteccion < self._n - 1          # no aparecio en la deteccion anterior
                if perdido and r.salio_del_cuadro():
                    continue
                px, py = r.prediccion(self._n)
                dist = ((p.centro[0] - px) ** 2 + (p.centro[1] - py) ** 2) ** 0.5
                if dist <= limite:
                    parejas.append((dist, i, sid))
        for _, i, sid in sorted(parejas):
            if i not in asignado and sid not in usados:
                asignado[i] = sid
                usados.add(sid)
        # 3) los que no se unieron con nadie son personas nuevas
        salida = []
        for i, p in enumerate(personas):
            if i not in asignado:
                asignado[i] = self._siguiente
                self._siguiente += 1
            sid = asignado[i]
            self._estable[p.id] = sid
            self._rastros[sid] = self._nuevo_rastro(sid, p, tamano_cuadro)
            salida.append(replace(p, id=sid))
        self._limpiar()
        return salida

    def _nuevo_rastro(self, sid: int, p, tamano_cuadro) -> _Rastro:
        anterior = self._rastros.get(sid)
        velocidad = (0.0, 0.0)
        if anterior is not None and self._n > anterior.deteccion:
            pasos = self._n - anterior.deteccion
            velocidad = ((p.centro[0] - anterior.centro[0]) / pasos, (p.centro[1] - anterior.centro[1]) / pasos)
        return _Rastro(p.centro, self._n, bordes_tocados(p, tamano_cuadro), velocidad)

    def _limpiar(self) -> None:
        viejos = [sid for sid, r in self._rastros.items() if self._n - r.deteccion > self.max_perdido]
        for sid in viejos:
            del self._rastros[sid]
        vivos = set(self._rastros)
        for id_seg in [i for i, sid in self._estable.items() if sid not in vivos]:
            del self._estable[id_seg]
