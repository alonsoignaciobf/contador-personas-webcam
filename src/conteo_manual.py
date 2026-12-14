"""E7: conteo manual en la terminal, con el MISMO reloj del PC que usa el contador.

La persona que cuenta mira la puerta (o la meta) y en cada cruce aprieta una
tecla. Cada marca queda con la hora del PC (milisegundos) y se escribe al
tiempo en un CSV, asi que nada se pierde si el programa se cierra mal.

Teclas (en la ventana de la terminal):
    e   entra            s   sale
    d   disparo (largada de la carrera, para tiempos_carrera.py)
    z   deshacer la ultima marca
    ESC o q   terminar
En Windows basta apretar la tecla. En otros sistemas (o si la entrada viene de un
archivo) se escribe la letra y Enter.

Uso:
    python src/conteo_manual.py                         # guarda en reportes/conteo_manual_<fecha>.csv
    python src/conteo_manual.py --nota "puerta lab"     # texto que va en cada fila
    python src/conteo_manual.py --salida reportes/manual_prueba1.csv

El CSV (n;fecha;hora;sentido;nota) es el que lee src/validar_conteo.py con --manual.
Solo guarda horas y sentidos: nada de nombres, imagenes ni video.
"""

import argparse
import csv
import sys
from datetime import datetime
from pathlib import Path

# --- Constantes ajustables ---
CARPETA = "reportes"                  # esta en .gitignore
TECLAS = {"e": "entra", "s": "sale", "d": "disparo"}
TECLA_DESHACER = "z"
TECLAS_SALIR = ("\x1b", "q")          # ESC o q
SEPARADOR_CSV = ";"
CODIFICACION_CSV = "utf-8-sig"
COLUMNAS = ["n", "fecha", "hora", "sentido", "nota"]


def hora_ms_coma(t: datetime) -> str:
    return t.strftime("%H:%M:%S,%f")[:-3]


class ConteoManual:
    """Guarda las marcas en memoria y reescribe el CSV completo en cada cambio (son pocas filas)."""

    def __init__(self, ruta: Path, nota: str = ""):
        self.ruta = Path(ruta)
        self.nota = nota
        self.marcas: list[tuple[datetime, str]] = []
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        self._guardar()

    def marcar(self, sentido: str, hora: datetime | None = None) -> None:
        self.marcas.append((hora or datetime.now(), sentido))
        self._guardar()

    def deshacer(self) -> tuple[datetime, str] | None:
        marca = self.marcas.pop() if self.marcas else None
        self._guardar()
        return marca

    def totales(self) -> dict[str, int]:
        t = {s: 0 for s in TECLAS.values()}
        for _, s in self.marcas:
            t[s] += 1
        return t

    def _guardar(self) -> None:
        with open(self.ruta, "w", newline="", encoding=CODIFICACION_CSV) as f:
            w = csv.writer(f, delimiter=SEPARADOR_CSV)
            w.writerow(COLUMNAS)
            for i, (hora, sentido) in enumerate(self.marcas, 1):
                w.writerow([i, hora.strftime("%Y-%m-%d"), hora_ms_coma(hora), sentido, self.nota])


def leer_teclas():
    """Entrega las teclas de a una. En Windows con msvcrt (sin Enter); si no, por lineas."""
    if sys.stdin.isatty():
        try:
            import msvcrt
        except ImportError:
            msvcrt = None
        if msvcrt:
            while True:
                yield msvcrt.getwch().lower()
    for linea in sys.stdin:
        yield linea.strip().lower()[:1]
    yield "q"                                  # fin de la entrada = terminar


def texto_totales(conteo: ConteoManual) -> str:
    t = conteo.totales()
    texto = f"entra {t['entra']}  sale {t['sale']}"
    return texto + (f"  disparo {t['disparo']}" if t["disparo"] else "")


def main() -> int:
    p = argparse.ArgumentParser(description="Conteo manual con el reloj del PC (e=entra, s=sale, "
                                            "d=disparo, z=deshacer, ESC=terminar).")
    p.add_argument("--salida", help="archivo CSV (por defecto reportes/conteo_manual_<fecha>.csv)")
    p.add_argument("--nota", default="", help="texto que va en cada fila (ej. lugar de la prueba)")
    args = p.parse_args()

    ruta = Path(args.salida or f"{CARPETA}/conteo_manual_{datetime.now():%Y-%m-%d_%H-%M-%S}.csv")
    conteo = ConteoManual(ruta, args.nota)
    print("Conteo manual: e=entra  s=sale  d=disparo  z=deshacer  ESC o q=terminar")
    print(f"Guardando en {ruta}")
    try:
        for tecla in leer_teclas():
            if tecla in TECLAS_SALIR:
                break
            if tecla in TECLAS:
                conteo.marcar(TECLAS[tecla])
                hora, sentido = conteo.marcas[-1]
                print(f"{hora_ms_coma(hora)}  {sentido:<7}  ({texto_totales(conteo)})")
            elif tecla == TECLA_DESHACER:
                marca = conteo.deshacer()
                print(f"Deshecha: {hora_ms_coma(marca[0])} {marca[1]}" if marca else "No hay marcas.")
    except KeyboardInterrupt:
        print("\nInterrumpido con Ctrl+C.")
    print(f"\nTotal: {texto_totales(conteo)}")
    print(f"CSV guardado en: {ruta}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
