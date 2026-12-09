"""Linea virtual: decide cuando el centro de una persona la cruza y en que sentido.

Es logica pura (sin camara ni modelo), por eso se puede probar con datos
sinteticos en tests/test_linea.py.

Convencion de sentidos: la linea va de p1 a p2. El "sentido 1" es pasar del
lado donde lado() > 0 al lado donde lado() < 0; el "sentido 2" es al reves.
En pantalla se dibuja una flecha que apunta hacia donde va el sentido 1.
Con la linea por defecto (vertical, de arriba hacia abajo) el sentido 1 es
moverse de izquierda a derecha en la imagen.

Cada cruce cuenta: si una persona entra y despues sale (sin dejar de verse),
son 2 cruces, uno en cada sentido. Para no contar el "temblor" de la caja
cuando alguien se queda parado sobre la linea, hay una franja de tolerancia
(margen) a cada lado: un lado solo cuenta como "confirmado" cuando el centro
queda fuera de esa franja, y el cruce se cuenta al confirmar el lado opuesto.
"""

from dataclasses import dataclass, field

# --- Constantes ajustables ---
NOMBRE_LINEA = "entrada"                 # nombre de la linea en los eventos
SENTIDOS = ("entra", "sale")             # (sentido 1, sentido 2)
MARGEN_RELATIVO = 0.05                   # franja a cada lado de la linea, como fraccion del lado
                                         # menor de la imagen (24 px en 640x480). Valor de partida,
                                         # NO medido: si cuenta de mas, subir; si pierde cruces, bajar.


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
    """Linea de conteo. Cuenta cada vez que un id pasa de un lado confirmado al otro."""
    p1: tuple[float, float]
    p2: tuple[float, float]
    nombre: str = NOMBRE_LINEA
    sentidos: tuple[str, str] = SENTIDOS
    margen: float = 0.0                  # pixeles de tolerancia a cada lado de la linea
    _confirmado: dict[int, tuple[int, tuple[float, float]]] = field(default_factory=dict, repr=False)
    _total: int = field(default=0, repr=False)

    def distancia(self, punto) -> float:
        """Distancia con signo del punto a la recta (el signo es el de lado())."""
        largo = ((self.p2[0] - self.p1[0]) ** 2 + (self.p2[1] - self.p1[1]) ** 2) ** 0.5
        return lado(self.p1, self.p2, punto) / largo

    def actualizar(self, id_: int, centro: tuple[float, float]) -> Cruce | None:
        """Recibe el centro actual de un id. Devuelve un Cruce si el centro quedo
        claramente del otro lado de la linea respecto de la ultima vez que se lo vio
        claramente de un lado (fuera de la franja de tolerancia)."""
        d = self.distancia(centro)
        if abs(d) <= self.margen or d == 0:
            return None                         # dentro de la franja: todavia no se decide
        signo = 1 if d > 0 else -1
        previo = self._confirmado.get(id_)
        self._confirmado[id_] = (signo, centro)
        if previo is None or previo[0] == signo:
            return None
        if not segmentos_se_cruzan(previo[1], centro, self.p1, self.p2):
            return None                         # paso por fuera de los extremos de la linea
        self._total += 1
        return Cruce(id_, self.nombre, self.sentidos[0] if previo[0] > 0 else self.sentidos[1])

    @property
    def total(self) -> int:
        return self._total


def normal_sentido_1(p1, p2) -> tuple[float, float]:
    """Vector unitario perpendicular a la linea que apunta hacia el sentido 1."""
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    largo = (dx * dx + dy * dy) ** 0.5
    return (dy / largo, -dx / largo)


def linea_desde_relativa(rel: tuple[float, float, float, float], ancho: int, alto: int,
                         nombre: str = NOMBRE_LINEA, sentidos: tuple[str, str] = SENTIDOS,
                         margen_relativo: float = MARGEN_RELATIVO) -> LineaVirtual:
    """Crea la linea a partir de coordenadas relativas (0 a 1) y el tamano del cuadro.
    margen_relativo: franja de tolerancia como fraccion del lado menor de la imagen."""
    x1, y1, x2, y2 = rel
    return LineaVirtual((x1 * ancho, y1 * alto), (x2 * ancho, y2 * alto), nombre, sentidos,
                        margen_relativo * min(ancho, alto))


def parsear_linea(texto: str) -> tuple[float, float, float, float]:
    """Convierte '0.5,0,0.5,1' en una tupla y valida que este entre 0 y 1."""
    partes = [float(v) for v in texto.split(",")]
    if len(partes) != 4 or not all(0 <= v <= 1 for v in partes):
        raise ValueError("la linea debe ser 'x1,y1,x2,y2' con valores entre 0 y 1")
    if partes[:2] == partes[2:]:
        raise ValueError("los dos puntos de la linea no pueden ser iguales")
    return tuple(partes)
