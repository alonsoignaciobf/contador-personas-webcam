"""Registro de eventos de cruce en memoria, resumen y exportacion a CSV.

Cada evento tiene los campos que servira para el proyecto final:
id, linea, direccion, hora (con milisegundos) y dorsal (vacio por ahora).
Los eventos viven solo en memoria; solo se escriben a disco si se pide
exportar (CSV) o generar el reporte (PDF).
"""

import csv
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

# --- Constantes ajustables ---
INTERVALO_MINUTOS = 15        # tamano de cada intervalo del resumen
FORMATO_HORA = "%H:%M:%S.%f"  # se recorta a milisegundos al mostrar
SEPARADOR_CSV = ";"           # Excel en espanol
CODIFICACION_CSV = "utf-8-sig"


@dataclass
class Evento:
    id: int
    linea: str
    direccion: str
    hora: datetime
    dorsal: str = ""          # se usara en la etapa de carreras (dorsal o ArUco)

    @property
    def hora_texto(self) -> str:
        return hora_ms(self.hora)


def hora_ms(t: datetime) -> str:
    """HH:MM:SS.mmm"""
    return t.strftime(FORMATO_HORA)[:-3]


def inicio_intervalo(t: datetime, minutos: int) -> datetime:
    """Redondea hacia abajo al inicio del intervalo (ej. 10:37 con 15 min -> 10:30)."""
    del_dia = t.hour * 60 + t.minute
    inicio = del_dia - del_dia % minutos
    return t.replace(hour=inicio // 60, minute=inicio % 60, second=0, microsecond=0)


@dataclass
class Resumen:
    total: int
    por_direccion: dict[str, int]
    por_intervalo: list[tuple[datetime, datetime, dict[str, int]]]  # (inicio, fin, conteo por direccion)
    primer_cruce: datetime | None
    ultimo_cruce: datetime | None


class RegistroEventos:
    def __init__(self, direcciones: tuple[str, ...] = ()):
        self.eventos: list[Evento] = []
        self.direcciones = list(direcciones)   # para que aparezcan aunque tengan 0

    def agregar(self, id_: int, linea: str, direccion: str, hora: datetime | None = None) -> Evento:
        evento = Evento(id_, linea, direccion, hora or datetime.now())
        self.eventos.append(evento)
        if direccion not in self.direcciones:
            self.direcciones.append(direccion)
        return evento

    def ultimos(self, n: int) -> list[Evento]:
        return self.eventos[-n:][::-1]   # el mas reciente primero

    def resumen(self, minutos: int = INTERVALO_MINUTOS) -> Resumen:
        por_dir = Counter({d: 0 for d in self.direcciones})
        por_dir.update(e.direccion for e in self.eventos)
        intervalos: dict[datetime, Counter] = {}
        for e in self.eventos:
            ini = inicio_intervalo(e.hora, minutos)
            intervalos.setdefault(ini, Counter())[e.direccion] += 1
        filas = []
        for ini in sorted(intervalos):
            conteo = {d: intervalos[ini].get(d, 0) for d in self.direcciones}
            filas.append((ini, ini + timedelta(minutes=minutos), conteo))
        horas = [e.hora for e in self.eventos]
        return Resumen(len(self.eventos), dict(por_dir), filas,
                       min(horas) if horas else None, max(horas) if horas else None)

    def texto_resumen(self, minutos: int = INTERVALO_MINUTOS) -> str:
        r = self.resumen(minutos)
        lineas = ["=== Resumen de cruces ===", f"Total: {r.total}"]
        for d, n in r.por_direccion.items():
            lineas.append(f"  {d}: {n}")
        if r.primer_cruce:
            lineas.append(f"Primer cruce: {hora_ms(r.primer_cruce)}  Ultimo cruce: {hora_ms(r.ultimo_cruce)}")
        lineas.append(f"Por intervalo de {minutos} min:")
        if not r.por_intervalo:
            lineas.append("  (sin cruces)")
        for ini, fin, conteo in r.por_intervalo:
            detalle = ", ".join(f"{d} {n}" for d, n in conteo.items())
            lineas.append(f"  {ini:%H:%M}-{fin:%H:%M}  total {sum(conteo.values())}  ({detalle})")
        return "\n".join(lineas)

    def exportar_csv(self, ruta: Path) -> Path:
        """Guarda los eventos para Excel en espanol (; y utf-8-sig)."""
        ruta = Path(ruta)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        with open(ruta, "w", newline="", encoding=CODIFICACION_CSV) as f:
            w = csv.writer(f, delimiter=SEPARADOR_CSV)
            w.writerow(["id", "linea", "direccion", "fecha", "hora", "dorsal"])
            for e in self.eventos:
                w.writerow([e.id, e.linea, e.direccion, e.hora.strftime("%Y-%m-%d"),
                            e.hora_texto.replace(".", ","), e.dorsal])   # coma decimal en los ms
        return ruta
