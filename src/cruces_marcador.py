"""Hora de cruce a partir del MARCADOR (no de la caja de la persona): para grupos.

Problema: cuando pasa un grupo apretado, YOLO junta o pierde personas, el seguidor
les cambia el id y el cruce de alguien no se registra (o queda "sin dorsal").
Pero su marcador muchas veces SI se ve en algunos cuadros antes y despues de la
linea. Idea:
  1. Cada lectura de marcador (en la caja de una persona o en toda la imagen) queda
     como un "avistamiento": dorsal, hora y distancia con signo a la linea.
  2. Si los avistamientos de un dorsal pasan de un lado de la linea al otro, la hora
     de cruce se ESTIMA interpolando el momento en que la distancia fue 0
     (metodo "marcador").
  3. Si un dorsal solo se vio acercandose (iba hacia la linea y desaparecio cerca),
     se busca un cruce "sin dorsal" registrado cerca de la hora en que debia cruzar y
     se le asigna ese dorsal (metodo "orden"); si no hay, se extrapola la hora con su
     velocidad (metodo "extrapolado").
  4. Un cruce registrado por la camara con ese dorsal siempre manda: lo estimado solo
     se agrega si ese dorsal no tiene cruce en ese sentido a menos de VENTANA_S.
Todo lo estimado queda marcado y va a la lista de revision. No usa cara ni ropa.
Es logica pura: se prueba con datos sinteticos en tests/test_cruces_marcador.py.
"""

from dataclasses import dataclass, replace
from datetime import datetime, timedelta

from linea import LineaVirtual, segmentos_se_cruzan
from registro import CruceRegistrado

# --- Constantes ajustables (valores de partida, NO medidos con personas reales) ---
VENTANA_S = 4.0            # un cruce estimado y uno registrado del mismo dorsal a menos de esto son el mismo
ACERCA_RELATIVO = 0.25     # "se acercaba": ultimo avistamiento a menos de esto (fraccion del ancho) de la linea
MAX_EXTRAPOLAR_S = 3.0     # no se extrapola un cruce a mas de esto despues del ultimo avistamiento
MAX_AVISTAMIENTOS = 200    # por dorsal (los mas viejos se descartan)
SIN_VER_S = 2.0            # en vivo solo se extrapola a quien lleva al menos esto sin verse (sin medir)

MARCADOR = "marcador"      # hora interpolada entre avistamientos a cada lado de la linea
ORDEN = "orden"            # dorsal asignado a un cruce "sin dorsal" cercano en el tiempo
EXTRAPOLADO = "extrapolado"


@dataclass
class Avistamiento:
    hora: datetime
    centro: tuple[float, float]
    distancia: float           # con signo, como LineaVirtual.distancia


@dataclass
class CruceEstimado:
    dorsal: str
    sentido: str
    hora: datetime
    metodo: str                # MARCADOR o EXTRAPOLADO (ORDEN se decide al combinar)


def _interpolar(a: Avistamiento, b: Avistamiento) -> datetime:
    """Hora en que la distancia paso por 0 entre a y b (lineal)."""
    fraccion = a.distancia / (a.distancia - b.distancia)
    return a.hora + (b.hora - a.hora) * fraccion


class TrayectoriasMarcador:
    """Junta los avistamientos de cada dorsal y estima sus cruces de la linea."""

    def __init__(self, linea: LineaVirtual, ancho: int, acerca_relativo: float = ACERCA_RELATIVO,
                 max_extrapolar_s: float = MAX_EXTRAPOLAR_S):
        self.linea = linea
        self.acerca = acerca_relativo * ancho
        self.max_extrapolar = timedelta(seconds=max_extrapolar_s)
        self.avistamientos: dict[str, list[Avistamiento]] = {}

    def agregar(self, dorsal: str, centro: tuple[float, float], hora: datetime) -> None:
        if not dorsal:
            return
        lista = self.avistamientos.setdefault(dorsal, [])
        lista.append(Avistamiento(hora, centro, self.linea.distancia(centro)))
        if len(lista) > MAX_AVISTAMIENTOS:
            del lista[0]

    def _cruces_de(self, dorsal: str, lista: list[Avistamiento]) -> list[CruceEstimado]:
        cruces, confirmado, ultimo_mismo_lado = [], 0, None
        margen = self.linea.margen
        for a in lista:
            if abs(a.distancia) <= margen or a.distancia == 0:
                continue
            signo = 1 if a.distancia > 0 else -1
            if confirmado and signo != confirmado and \
                    segmentos_se_cruzan(ultimo_mismo_lado.centro, a.centro, self.linea.p1, self.linea.p2):
                sentido = self.linea.sentidos[0] if confirmado > 0 else self.linea.sentidos[1]
                cruces.append(CruceEstimado(dorsal, sentido, _interpolar(ultimo_mismo_lado, a), MARCADOR))
            confirmado, ultimo_mismo_lado = signo, a
        return cruces

    def _extrapolar(self, dorsal: str, lista: list[Avistamiento]) -> CruceEstimado | None:
        """Si al final se acercaba a la linea y dejo de verse cerca, hora en que la habria cruzado."""
        utiles = [a for a in lista if a.distancia != 0]
        if len(utiles) < 2:
            return None
        a, b = utiles[-2], utiles[-1]
        dt = (b.hora - a.hora).total_seconds()
        if dt <= 0 or abs(b.distancia) > self.acerca or (a.distancia > 0) != (b.distancia > 0):
            return None
        velocidad = (b.distancia - a.distancia) / dt              # px/s, signo hacia la linea
        if velocidad == 0 or (b.distancia > 0) == (velocidad > 0):
            return None                                           # se alejaba de la linea
        faltan = timedelta(seconds=-b.distancia / velocidad)
        if faltan > self.max_extrapolar:
            return None
        sentido = self.linea.sentidos[0] if b.distancia > 0 else self.linea.sentidos[1]
        return CruceEstimado(dorsal, sentido, b.hora + faltan, EXTRAPOLADO)

    def estimaciones(self, ahora: datetime | None = None,
                     sin_ver_s: float = SIN_VER_S) -> list[CruceEstimado]:
        """Cruces por marcador de todos los dorsales; y, para quien no cruzo, la extrapolacion.
        En vivo (con `ahora`) solo se extrapola a quien ya lleva `sin_ver_s` sin verse: si no,
        se anunciaria un cruce que la camara todavia puede ver. Al cerrar, `ahora` = None."""
        salida = []
        for dorsal, lista in self.avistamientos.items():
            cruces = self._cruces_de(dorsal, lista)
            if cruces:
                salida += cruces
            elif ahora is None or (lista and (ahora - lista[-1].hora).total_seconds() >= sin_ver_s):
                extra = self._extrapolar(dorsal, lista)
                if extra:
                    salida.append(extra)
        return sorted(salida, key=lambda c: c.hora)


def combinar(cruces: list[CruceRegistrado], estimaciones: list[CruceEstimado],
             ventana_s: float = VENTANA_S) -> list[CruceRegistrado]:
    """Devuelve una lista nueva de cruces (CruceRegistrado de registro.py, ya con su dorsal final):
      - una estimacion de un dorsal que ya tiene cruce registrado en ese sentido cerca: se descarta;
      - si hay un cruce registrado SIN dorsal, del mismo sentido y cerca en el tiempo (el mas
        cercano), ese cruce toma el dorsal (metodo ORDEN) y conserva su hora de camara;
      - si no, se agrega un cruce nuevo con la hora estimada (metodo MARCADOR o EXTRAPOLADO).
    Los cruces registrados no se borran ni se mueven."""
    ventana = timedelta(seconds=ventana_s)
    salida = [replace(c) for c in cruces]
    for e in estimaciones:
        if any(c.dorsal == e.dorsal and c.sentido == e.sentido and abs(c.hora - e.hora) <= ventana
               for c in salida):
            continue
        libres = [c for c in salida if not c.dorsal and c.sentido == e.sentido and abs(c.hora - e.hora) <= ventana]
        if libres:
            elegido = min(libres, key=lambda c: abs(c.hora - e.hora))
            elegido.dorsal, elegido.metodo = e.dorsal, ORDEN
        else:
            salida.append(CruceRegistrado(e.hora, -1, e.sentido, e.dorsal, e.metodo))   # id -1: sin persona
    return sorted(salida, key=lambda c: c.hora)
