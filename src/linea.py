"""Linea virtual: decide cuando el centro de una persona la cruza y en que sentido.

Es logica pura (sin camara ni modelo), por eso se puede probar con datos
sinteticos en tests/test_linea.py.

Convencion de sentidos: la linea va de p1 a p2. El "sentido 1" es pasar del
lado donde lado() > 0 al lado donde lado() < 0; el "sentido 2" es al reves.
En pantalla se dibuja una flecha que apunta hacia donde va el sentido 1.
Con la linea por defecto (vertical, de arriba hacia abajo) el sentido 1 es
moverse de izquierda a derecha en la imagen.
"""

from dataclasses import dataclass, field

# --- Constantes ajustables ---
NOMBRE_LINEA = "entrada"                 # nombre de la linea en los eventos
SENTIDOS = ("entra", "sale")             # (sentido 1, sentido 2)


@dataclass
class Cruce:
    """Un cruce detectado (todavia sin hora: la hora la pone el registro)."""
    id: int
    linea: str
    direccion: str


def lado(p1, p2, punto) -> float:
    """Producto cruz de p1->p2 con p1->punto: el signo dice de que lado esta el punto
    (0 = justo sobre la linea)."""
    (x1, y1), (x2, y2), (px, py) = p1, p2, punto
    return (x2 - x1) * (py - y1) - (y2 - y1) * (px - x1)


def segmentos_se_cruzan(a, b, p1, p2) -> bool:
    """True si el tramo a->b corta al segmento p1-p2 (incluye tocar un extremo)."""
    d1, d2 = lado(p1, p2, a), lado(p1, p2, b)
    d3, d4 = lado(a, b, p1), lado(a, b, p2)
    return d1 * d2 < 0 and d3 * d4 <= 0


@dataclass
class LineaVirtual:
    """Linea de conteo. Cada id se cuenta una sola vez por linea."""
    p1: tuple[float, float]
    p2: tuple[float, float]
    nombre: str = NOMBRE_LINEA
    sentidos: tuple[str, str] = SENTIDOS
    _ultimo_centro: dict[int, tuple[float, float]] = field(default_factory=dict, repr=False)
    _contados: set[int] = field(default_factory=set, repr=False)

    def actualizar(self, id_: int, centro: tuple[float, float]) -> Cruce | None:
        """Recibe el centro actual de un id. Devuelve un Cruce si entre el cuadro
        anterior y este el centro paso al otro lado de la linea."""
        anterior = self._ultimo_centro.get(id_)
        if lado(self.p1, self.p2, centro) != 0:
            self._ultimo_centro[id_] = centro   # sobre la linea no actualiza: espera a que la pase
        if anterior is None or id_ in self._contados:
            return None
        if not segmentos_se_cruzan(anterior, centro, self.p1, self.p2):
            return None
        self._contados.add(id_)
        sentido = self.sentidos[0] if lado(self.p1, self.p2, anterior) > 0 else self.sentidos[1]
        return Cruce(id_, self.nombre, sentido)

    @property
    def total(self) -> int:
        return len(self._contados)


def normal_sentido_1(p1, p2) -> tuple[float, float]:
    """Vector unitario perpendicular a la linea que apunta hacia el sentido 1."""
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    largo = (dx * dx + dy * dy) ** 0.5
    return (dy / largo, -dx / largo)


def linea_desde_relativa(rel: tuple[float, float, float, float], ancho: int, alto: int,
                         nombre: str = NOMBRE_LINEA, sentidos: tuple[str, str] = SENTIDOS) -> LineaVirtual:
    """Crea la linea a partir de coordenadas relativas (0 a 1) y el tamano del cuadro."""
    x1, y1, x2, y2 = rel
    return LineaVirtual((x1 * ancho, y1 * alto), (x2 * ancho, y2 * alto), nombre, sentidos)


def parsear_linea(texto: str) -> tuple[float, float, float, float]:
    """Convierte '0.5,0,0.5,1' en una tupla y valida que este entre 0 y 1."""
    partes = [float(v) for v in texto.split(",")]
    if len(partes) != 4 or not all(0 <= v <= 1 for v in partes):
        raise ValueError("la linea debe ser 'x1,y1,x2,y2' con valores entre 0 y 1")
    if partes[:2] == partes[2:]:
        raise ValueError("los dos puntos de la linea no pueden ser iguales")
    return tuple(partes)
