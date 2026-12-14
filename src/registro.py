"""Registro por persona: hora de entrada, hora de salida y cuanto se demoro.

Cada cruce de la linea llega con el id de la persona (y, mas adelante, su
dorsal). Reglas:
  - "entra": abre una fila nueva para esa persona con su hora de entrada.
  - "sale": cierra la fila abierta de esa persona (hora de salida y demora).
  - "sale" sin un "entra" previo de esa persona: se ignora (no se registra).
  - "entra" de alguien que ya tiene una fila abierta: se ignora (se deja la
    primera hora de entrada).
  - Si alguien entra de nuevo despues de haber salido, es una fila nueva.
  - Quien entro y no salio antes de cerrar queda sin hora de salida.
La persona se reconoce por su dorsal si lo tiene; si no, por el id del seguidor.

Aparte, se guarda la lista de TODOS los cruces tal como pasaron (tambien los
ignorados), con hora, id, sentido y dorsal. Es la entrada de la validacion
contra un conteo manual (E7, src/validar_conteo.py) y de los tiempos de
carrera (E8, src/tiempos_carrera.py).

Las filas viven solo en memoria; solo se escriben a disco si se pide
exportar (CSV) o generar el reporte (PDF).
"""

import csv
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

# --- Constantes ajustables ---
SENTIDOS = ("entra", "sale")  # (nombre de la entrada, nombre de la salida)
FORMATO_HORA = "%H:%M:%S.%f"  # se recorta a milisegundos al mostrar
SEPARADOR_CSV = ";"           # Excel en espanol
CODIFICACION_CSV = "utf-8-sig"
SIN_SALIDA = "sin salida"     # texto para quien entro y no salio antes de cerrar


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

    @property
    def demora(self) -> timedelta | None:
        return self.salida - self.entrada if self.salida else None

    @property
    def ultima_hora(self) -> datetime:
        return self.salida or self.entrada

    def textos(self) -> tuple[str, str, str]:
        """(entrada, salida, demora) listos para mostrar."""
        if self.salida is None:
            return hora_ms(self.entrada), SIN_SALIDA, ""
        return hora_ms(self.entrada), hora_ms(self.salida), demora_texto(self.demora)


@dataclass
class CruceRegistrado:
    """Un cruce tal como paso (aunque el registro por persona lo haya ignorado)."""
    hora: datetime
    id: int
    sentido: str
    dorsal: str = ""


@dataclass
class Resumen:
    entraron: int
    salieron: int
    sin_salida: int


class RegistroPersonas:
    def __init__(self, sentidos: tuple[str, str] = SENTIDOS):
        self.entra, self.sale = sentidos
        self.visitas: list[Visita] = []
        self.ignoradas = 0                  # salidas sin entrada previa (solo se cuentan)
        self.cruces: list[CruceRegistrado] = []   # todos los cruces, en orden

    def _abierta(self, id_: int, dorsal: str) -> Visita | None:
        """La fila sin salida de esta persona: primero por dorsal, si no por id."""
        abiertas = [v for v in self.visitas if v.salida is None]
        if dorsal:
            for v in abiertas:
                if v.dorsal == dorsal:
                    return v
        for v in abiertas:
            if v.id == id_:
                return v
        return None

    def agregar(self, id_: int, direccion: str, hora: datetime | None = None,
                dorsal: str = "") -> Visita | None:
        """Registra un cruce. Devuelve la fila creada o cerrada, o None si se ignoro."""
        hora = hora or datetime.now()
        if direccion not in (self.entra, self.sale):
            raise ValueError(f"direccion desconocida: {direccion!r}")
        self.cruces.append(CruceRegistrado(hora, id_, direccion, dorsal))
        abierta = self._abierta(id_, dorsal)
        if direccion == self.entra:
            if abierta:
                return None                 # ya estaba adentro
            visita = Visita(id_, hora, dorsal=dorsal)
            self.visitas.append(visita)
            return visita
        if direccion == self.sale:
            if abierta is None:
                self.ignoradas += 1         # salio sin haber entrado: no se registra
                return None
            abierta.salida = hora
            if dorsal and not abierta.dorsal:
                abierta.dorsal = dorsal
            return abierta
        return None  # pragma: no cover (direccion ya validada arriba)

    def ultimas(self, n: int) -> list[Visita]:
        """Las n filas que cambiaron mas recien (la mas reciente primero)."""
        return sorted(self.visitas, key=lambda v: v.ultima_hora, reverse=True)[:n]

    def resumen(self) -> Resumen:
        salieron = sum(1 for v in self.visitas if v.salida)
        return Resumen(len(self.visitas), salieron, len(self.visitas) - salieron)

    def texto_resumen(self) -> str:
        r = self.resumen()
        lineas = ["=== Entradas y salidas ===",
                  f"Entraron: {r.entraron}", f"Salieron: {r.salieron}", f"Sin salida: {r.sin_salida}"]
        if self.ignoradas:
            lineas.append(f"(salidas sin entrada previa, no registradas: {self.ignoradas})")
        if not self.visitas:
            lineas.append("  (nadie entro)")
        for i, v in enumerate(self.visitas, 1):
            entrada, salida, demora = v.textos()
            dorsal = f"  dorsal {v.dorsal}" if v.dorsal else ""
            sale = f"sale {salida}  {demora}" if v.salida else SIN_SALIDA
            lineas.append(f"  {i:>3}. id {v.id}{dorsal}  entra {entrada}  {sale}")
        return "\n".join(lineas)

    def exportar_csv(self, ruta: Path) -> Path:
        """Una fila por persona, para Excel en espanol (; coma decimal y utf-8-sig).
        demora_s: segundos con 3 decimales; vacia si no salio."""
        ruta = Path(ruta)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        with open(ruta, "w", newline="", encoding=CODIFICACION_CSV) as f:
            w = csv.writer(f, delimiter=SEPARADOR_CSV)
            w.writerow(["n", "id", "dorsal", "fecha", "hora_entrada", "hora_salida", "demora_s"])
            for i, v in enumerate(self.visitas, 1):
                salida = hora_ms(v.salida).replace(".", ",") if v.salida else ""
                demora = f"{v.demora.total_seconds():.3f}".replace(".", ",") if v.salida else ""
                w.writerow([i, v.id, v.dorsal, v.entrada.strftime("%Y-%m-%d"),
                            hora_ms(v.entrada).replace(".", ","), salida, demora])
        return ruta

    def exportar_cruces_csv(self, ruta: Path) -> Path:
        """Un cruce por fila, en orden y sin filtrar (para validar y para tiempos de carrera).
        Columnas: n;fecha;hora;id;sentido;dorsal. Hora con milisegundos y coma decimal."""
        ruta = Path(ruta)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        with open(ruta, "w", newline="", encoding=CODIFICACION_CSV) as f:
            w = csv.writer(f, delimiter=SEPARADOR_CSV)
            w.writerow(["n", "fecha", "hora", "id", "sentido", "dorsal"])
            for i, c in enumerate(self.cruces, 1):
                w.writerow([i, c.hora.strftime("%Y-%m-%d"), hora_ms(c.hora).replace(".", ","),
                            c.id, c.sentido, c.dorsal])
        return ruta
