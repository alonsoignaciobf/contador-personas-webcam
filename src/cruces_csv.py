"""Lee los CSV de cruces (los del contador con --exportar y los del conteo manual).

Formato (Excel en espanol: separador ; y utf-8-sig). Columnas que se usan:
    hora     HH:MM:SS, HH:MM:SS,mmm o HH:MM:SS.mmm (puede ir vacia: ver tiempos_carrera.py)
    sentido  ej. entra / sale (en el conteo manual tambien "disparo")
    id       opcional (el id del seguidor)
    dorsal   opcional
    nota     opcional (texto libre)
    metodo   opcional: vacio = cruce de la camara; marcador / orden / extrapolado = estimado
Otras columnas (n, fecha, ...) se ignoran. Es logica pura: se prueba en tests/test_cruces_csv.py.
"""

import csv
from dataclasses import dataclass
from pathlib import Path

# --- Constantes ajustables ---
SEPARADOR_CSV = ";"
CODIFICACION_CSV = "utf-8-sig"


@dataclass
class Fila:
    """Un cruce leido de un CSV. hora en segundos desde la medianoche (None si venia vacia)."""
    linea: int                 # numero de fila en el archivo (para los mensajes)
    hora: float | None
    sentido: str
    id: str = ""
    dorsal: str = ""
    nota: str = ""
    metodo: str = ""           # vacio = cruce de la camara; si no, estimado (marcador, orden, extrapolado)


def parsear_hora(texto: str) -> float:
    """'10:02:05,123' -> segundos desde la medianoche (36125.123). Acepta coma o punto."""
    texto = texto.strip().replace(",", ".")
    partes = texto.split(":")
    if len(partes) not in (2, 3):
        raise ValueError(f"hora invalida: {texto!r} (se espera HH:MM:SS)")
    try:
        h, m = int(partes[0]), int(partes[1])
        s = float(partes[2]) if len(partes) == 3 else 0.0
    except ValueError:
        raise ValueError(f"hora invalida: {texto!r} (se espera HH:MM:SS)") from None
    if not (0 <= h < 24 and 0 <= m < 60 and 0 <= s < 60):
        raise ValueError(f"hora fuera de rango: {texto!r}")
    return h * 3600 + m * 60 + s


def hora_texto(seg: float) -> str:
    """36125.123 -> '10:02:05,123' (coma decimal, para Excel en espanol)."""
    ms = round(seg * 1000)
    s, ms = divmod(ms, 1000)
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d},{ms:03d}"


def tiempo_texto(seg: float) -> str:
    """Duracion H:MM:SS,d (decimas). 1265.34 -> '0:21:05,3'. Negativa con signo '-'."""
    signo = "-" if seg < 0 else ""
    decimas = round(abs(seg) * 10)
    s, d = divmod(decimas, 10)
    return f"{signo}{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d},{d}"


def leer_cruces(ruta: Path, hora_obligatoria: bool = True) -> list[Fila]:
    """Lee el CSV en el orden del archivo. Las filas totalmente vacias se saltan."""
    filas = []
    with open(ruta, newline="", encoding=CODIFICACION_CSV) as f:
        lector = csv.DictReader(f, delimiter=SEPARADOR_CSV)
        if not lector.fieldnames or "sentido" not in lector.fieldnames or "hora" not in lector.fieldnames:
            raise ValueError(f"{ruta}: faltan las columnas 'hora' y 'sentido' (separador ';')")
        for d in lector:
            n = lector.line_num                       # fila en Excel (las vacias tambien cuentan)
            d = {k: (v or "").strip() for k, v in d.items() if k}
            if not any(d.values()):
                continue
            if not d["hora"]:
                if hora_obligatoria:
                    raise ValueError(f"{ruta}: la fila {n} no tiene hora")
                hora = None
            else:
                try:
                    hora = parsear_hora(d["hora"])
                except ValueError as e:
                    raise ValueError(f"{ruta}: fila {n}: {e}") from None
            filas.append(Fila(n, hora, d["sentido"].lower(), d.get("id", ""), d.get("dorsal", ""),
                              d.get("nota", ""), d.get("metodo", "")))
    return filas
