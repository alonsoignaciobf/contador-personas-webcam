"""Registro por DORSAL: hora de entrada, hora de salida y cuanto se demoro.

Solo se registran personas con dorsal (marcador ArUco leido). Una fila por dorsal:
  - entrada = la primera vez que ese dorsal cruza "entra";
  - salida  = la ultima vez que cruza "sale" despues de haber entrado;
  - "sale" de un dorsal que no entro antes: se ignora (solo se cuenta).
  - Quien entro y no salio antes de cerrar queda "sin salida".
Un cruce SIN dorsal (no se leyo el marcador) no crea fila: solo se cuenta aparte,
por sentido. Si despues se lee el marcador de esa persona, reconstruir() rehace las
filas con el dorsal final y el cruce pasa a su fila.

Internamente cada cruce guarda el id del seguidor (para saber a quien pertenece una
lectura del marcador), pero el id no se muestra en ninguna parte.

Aparte, se guarda la lista de TODOS los cruces tal como pasaron (tambien los
ignorados y los sin dorsal), con hora, sentido y dorsal. Es la entrada de la
validacion contra un conteo manual (E7, src/validar_conteo.py) y de los tiempos de
carrera (E8, src/tiempos_carrera.py).

Las filas viven solo en memoria; solo se escriben a disco si se pide
exportar (CSV) o generar el reporte (PDF).
"""

import csv
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

# --- Constantes ajustables ---
SENTIDOS = ("entra", "sale")  # (nombre de la entrada, nombre de la salida)
FORMATO_HORA = "%H:%M:%S.%f"  # se recorta a milisegundos al mostrar
SEPARADOR_CSV = ";"           # Excel en espanol
CODIFICACION_CSV = "utf-8-sig"
SIN_SALIDA = "sin salida"     # texto para quien entro y no salio antes de cerrar
MARCA_ESTIMADA = "*"          # junto a una hora estimada (no registrada directo por la camara)
SIN_DORSAL = "sin dorsal"     # texto para quien no se le leyo el marcador


def hora_ms(t: datetime) -> str:
    """HH:MM:SS.mmm"""
    return t.strftime(FORMATO_HORA)[:-3]


def demora_texto(d: timedelta, decimal: str = ",") -> str:
    """H:MM:SS,d (con decimas de segundo). Ej. 0:01:05,3"""
    decimas = round(d.total_seconds() * 1000) // 100   # redondea a ms antes (evita 4,2 -> 4,1)
    seg, dec = divmod(decimas, 10)
    return f"{seg // 3600}:{seg % 3600 // 60:02d}:{seg % 60:02d}{decimal}{dec}"


@dataclass
class Visita:
    """Una persona: cuando entro y, si ya salio, cuando salio."""
    id: int
    entrada: datetime
    salida: datetime | None = None
    dorsal: str = ""          # se llena cuando se lean los dorsales (ArUco)
    metodo_entrada: str = ""  # "" = hora de la camara; si no, como se estimo (marcador, orden, extrapolado)
    metodo_salida: str = ""
    ids: list[int] = field(default_factory=list)   # todos los ids del seguidor de esta fila

    def __post_init__(self):
        if not self.ids:
            self.ids = [self.id]

    @property
    def nombre(self) -> str:
        """Como se muestra a la persona: por su dorsal."""
        return f"dorsal {self.dorsal}" if self.dorsal else SIN_DORSAL

    @property
    def demora(self) -> timedelta | None:
        return self.salida - self.entrada if self.salida else None

    @property
    def ultima_hora(self) -> datetime:
        return self.salida or self.entrada

    def textos(self) -> tuple[str, str, str]:
        """(entrada, salida, demora) listos para mostrar. Una hora estimada lleva '*'."""
        entrada = hora_ms(self.entrada) + (MARCA_ESTIMADA if self.metodo_entrada else "")
        if self.salida is None:
            return entrada, SIN_SALIDA, ""
        salida = hora_ms(self.salida) + (MARCA_ESTIMADA if self.metodo_salida else "")
        return entrada, salida, demora_texto(self.demora)


@dataclass
class CruceRegistrado:
    """Un cruce tal como paso (aunque el registro por persona lo haya ignorado)."""
    hora: datetime
    id: int
    sentido: str
    dorsal: str = ""
    metodo: str = ""        # "" = registrado por la camara; si no, como se estimo (cruces_marcador.py)


@dataclass
class Resumen:
    entraron: int
    salieron: int
    sin_salida: int
    sin_dorsal_entra: int = 0       # cruces sin dorsal leido (no tienen fila)
    sin_dorsal_sale: int = 0


class RegistroPersonas:
    def __init__(self, sentidos: tuple[str, str] = SENTIDOS):
        self.entra, self.sale = sentidos
        self.visitas: list[Visita] = []
        self.ignoradas = 0                  # salidas de un dorsal que no entro (solo se cuentan)
        self.cruces: list[CruceRegistrado] = []   # todos los cruces, en orden

    def fila(self, dorsal: str) -> Visita | None:
        for v in self.visitas:
            if v.dorsal == dorsal:
                return v
        return None

    @classmethod
    def desde_cruces(cls, cruces: list[CruceRegistrado], sentidos: tuple[str, str] = SENTIDOS
                     ) -> "RegistroPersonas":
        """Registro armado con una lista de cruces (en orden de hora)."""
        r = cls(sentidos)
        for c in sorted(cruces, key=lambda c: c.hora):
            r.agregar(c.id, c.sentido, c.hora, c.dorsal, c.metodo)
        return r

    @property
    def estimadas(self) -> int:
        """Horas de entrada o salida que no vienen directo de la camara."""
        return sum(bool(v.metodo_entrada) + bool(v.salida and v.metodo_salida) for v in self.visitas)

    def agregar(self, id_: int, direccion: str, hora: datetime | None = None,
                dorsal: str = "", metodo: str = "") -> Visita | None:
        """Registra un cruce. Devuelve la fila del dorsal creada o cambiada, o None si el cruce
        no cambio ninguna fila (sin dorsal, ya habia entrado o salio sin entrar)."""
        hora = hora or datetime.now()
        if direccion not in (self.entra, self.sale):
            raise ValueError(f"direccion desconocida: {direccion!r}")
        self.cruces.append(CruceRegistrado(hora, id_, direccion, dorsal, metodo))
        if not dorsal:
            return None                     # sin dorsal: solo queda en la lista de cruces
        fila = self.fila(dorsal)
        if fila is not None and id_ not in fila.ids:
            fila.ids.append(id_)
        if direccion == self.entra:
            if fila:
                return None                 # ya habia entrado: vale la primera entrada
            fila = Visita(id_, hora, dorsal=dorsal, metodo_entrada=metodo)
            self.visitas.append(fila)
            return fila
        if fila is None:
            self.ignoradas += 1             # salio sin haber entrado: no se registra
            return None
        fila.salida, fila.metodo_salida = hora, metodo     # vale la ultima salida
        return fila

    def sin_dorsal(self, sentido: str) -> int:
        return sum(1 for c in self.cruces if not c.dorsal and c.sentido == sentido)

    def reconstruir(self, dorsal_de_id) -> "RegistroPersonas":
        """Registro nuevo armado otra vez con todos los cruces, usando el dorsal FINAL de cada id
        (dorsal_de_id(id) -> str; si da "", se usa el dorsal que tenia el cruce)."""
        nuevo = RegistroPersonas((self.entra, self.sale))
        for c in self.cruces:
            nuevo.agregar(c.id, c.sentido, c.hora, (dorsal_de_id(c.id) if c.id >= 0 else "") or c.dorsal,
                          c.metodo)
        return nuevo

    def ultimas(self, n: int) -> list[Visita]:
        """Las n filas que cambiaron mas recien (la mas reciente primero)."""
        return sorted(self.visitas, key=lambda v: v.ultima_hora, reverse=True)[:n]

    def resumen(self) -> Resumen:
        salieron = sum(1 for v in self.visitas if v.salida)
        return Resumen(len(self.visitas), salieron, len(self.visitas) - salieron,
                       self.sin_dorsal(self.entra), self.sin_dorsal(self.sale))

    def texto_resumen(self) -> str:
        r = self.resumen()
        lineas = ["=== Entradas y salidas ===",
                  f"Entraron: {r.entraron}", f"Salieron: {r.salieron}", f"Sin salida: {r.sin_salida}"]
        if r.sin_dorsal_entra or r.sin_dorsal_sale:
            lineas.append(f"Cruces sin dorsal leido (no registrados): entra {r.sin_dorsal_entra}, "
                          f"sale {r.sin_dorsal_sale}")
        if self.ignoradas:
            lineas.append(f"(salidas sin entrada previa, no registradas: {self.ignoradas})")
        if not self.visitas:
            lineas.append("  (ningun dorsal entro)")
        for i, v in enumerate(self.visitas, 1):
            entrada, salida, demora = v.textos()
            sale = f"sale {salida}  {demora}" if v.salida else SIN_SALIDA
            lineas.append(f"  {i:>3}. {v.nombre}  entra {entrada}  {sale}")
        if self.estimadas:
            lineas.append(f"  ({MARCA_ESTIMADA} hora estimada con el marcador: revisar)")
        return "\n".join(lineas)

    def exportar_csv(self, ruta: Path) -> Path:
        """Una fila por dorsal, para Excel en espanol (; coma decimal y utf-8-sig).
        metodo_*: vacio = hora de la camara; si no, como se estimo (ver cruces_marcador.py).
        demora_s: segundos con 3 decimales; vacia si no salio."""
        ruta = Path(ruta)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        with open(ruta, "w", newline="", encoding=CODIFICACION_CSV) as f:
            w = csv.writer(f, delimiter=SEPARADOR_CSV)
            w.writerow(["n", "dorsal", "fecha", "hora_entrada", "hora_salida", "demora_s",
                        "metodo_entrada", "metodo_salida"])
            for i, v in enumerate(self.visitas, 1):
                salida = hora_ms(v.salida).replace(".", ",") if v.salida else ""
                demora = f"{v.demora.total_seconds():.3f}".replace(".", ",") if v.salida else ""
                w.writerow([i, v.dorsal, v.entrada.strftime("%Y-%m-%d"),
                            hora_ms(v.entrada).replace(".", ","), salida, demora,
                            v.metodo_entrada, v.metodo_salida if v.salida else ""])
        return ruta

    def exportar_cruces_csv(self, ruta: Path) -> Path:
        """Un cruce por fila, en orden y sin filtrar (para validar y para tiempos de carrera).
        Columnas: n;fecha;hora;sentido;dorsal;metodo (metodo vacio = camara; si no, hora o dorsal
        estimados: marcador, orden o extrapolado). Hora con milisegundos y coma decimal."""
        ruta = Path(ruta)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        with open(ruta, "w", newline="", encoding=CODIFICACION_CSV) as f:
            w = csv.writer(f, delimiter=SEPARADOR_CSV)
            w.writerow(["n", "fecha", "hora", "sentido", "dorsal", "metodo"])
            for i, c in enumerate(self.cruces, 1):
                w.writerow([i, c.hora.strftime("%Y-%m-%d"), hora_ms(c.hora).replace(".", ","),
                            c.sentido, c.dorsal, c.metodo])
        return ruta
