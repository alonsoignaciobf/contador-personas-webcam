"""E7: compara los cruces del programa con un conteo manual y reporta el error medido.

Entradas:
  --programa  CSV de cruces del contador (contador_personas.py --exportar -> *_cruces.csv)
  --manual    CSV del conteo manual (conteo_manual.py, o la plantilla de docs/plantillas
              llenada a mano). Si el manual no tiene horas, solo se comparan los totales.

Que reporta, por sentido y en total:
  1. Totales: manual, programa, diferencia y error porcentual (programa - manual) / manual.
  2. Si ambos tienen hora: empareja cada cruce manual con uno del programa del mismo
     sentido a no mas de --tolerancia segundos. Asi se separan los errores que se
     compensan (uno perdido y otro contado de mas dan diferencia 0):
       aciertos, perdidos (en el manual y no en el programa), de mas (al reves),
       sensibilidad = aciertos / manual,  precision = aciertos / programa.

Uso:
    python src/validar_conteo.py --programa reportes/reporte_..._cruces.csv --manual reportes/conteo_manual_....csv
    python src/validar_conteo.py ... --tolerancia 3 --desfase -1.5
    python src/validar_conteo.py ... --desde 10:00:00 --hasta 10:30:00 --exportar reportes/validacion.csv

--desfase: segundos que hay que SUMAR a las horas del manual para llevarlas al reloj
del programa (0 si se conto con conteo_manual.py en el mismo PC).
"""

import argparse
import csv
import sys
from dataclasses import dataclass
from pathlib import Path

from cruces_csv import CODIFICACION_CSV, SEPARADOR_CSV, Fila, hora_texto, leer_cruces, parsear_hora

# --- Constantes ajustables ---
TOLERANCIA_S = 2.0          # ventana para emparejar un cruce manual con uno del programa.
                            # Valor de partida, NO medido: la reaccion de quien cuenta y la
                            # deteccion lenta (~2-3 detecciones/s en el notebook) suman retraso.
SENTIDOS = "entra,sale"


@dataclass
class Pareja:
    sentido: str
    manual: float | None        # hora (s desde medianoche) o None si es "de mas"
    programa: float | None      # None si es "perdido"

    @property
    def resultado(self) -> str:
        if self.manual is not None and self.programa is not None:
            return "acierto"
        return "perdido" if self.programa is None else "de mas"


@dataclass
class Metricas:
    sentido: str
    manual: int
    programa: int
    aciertos: int | None = None     # None si no se pudo emparejar (manual sin horas)
    perdidos: int | None = None
    de_mas: int | None = None

    @property
    def diferencia(self) -> int:
        return self.programa - self.manual

    @property
    def error_pct(self) -> float | None:
        return 100.0 * self.diferencia / self.manual if self.manual else None

    @property
    def sensibilidad(self) -> float | None:
        return 100.0 * self.aciertos / self.manual if self.aciertos is not None and self.manual else None

    @property
    def precision(self) -> float | None:
        return 100.0 * self.aciertos / self.programa if self.aciertos is not None and self.programa else None


def emparejar(manual: list[float], programa: list[float], tolerancia: float, sentido: str = "") -> list[Pareja]:
    """Empareja horas del mismo sentido respetando el orden en el tiempo (como alinear dos
    listas): busca la MAYOR cantidad de parejas a no mas de 'tolerancia' segundos y, entre
    las que empatan, la de menor diferencia total. Cada hora se usa una sola vez.
    Devuelve aciertos, perdidos y de mas, ordenados por hora."""
    manual, programa = sorted(manual), sorted(programa)
    n, m = len(manual), len(programa)
    # mejor[i][j] = (parejas, -suma de diferencias) usando manual[i:] y programa[j:]
    mejor = [[(0, 0.0)] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            opciones = [mejor[i + 1][j], mejor[i][j + 1]]
            dif = abs(manual[i] - programa[j])
            if dif <= tolerancia:
                k, d = mejor[i + 1][j + 1]
                opciones.append((k + 1, d - dif))
            mejor[i][j] = max(opciones)
    parejas, i, j = [], 0, 0
    while i < n and j < m:
        dif = abs(manual[i] - programa[j])
        if dif <= tolerancia and mejor[i][j] == (mejor[i + 1][j + 1][0] + 1, mejor[i + 1][j + 1][1] - dif):
            parejas.append(Pareja(sentido, manual[i], programa[j]))
            i, j = i + 1, j + 1
        elif mejor[i][j] == mejor[i + 1][j]:
            parejas.append(Pareja(sentido, manual[i], None))
            i += 1
        else:
            parejas.append(Pareja(sentido, None, programa[j]))
            j += 1
    parejas += [Pareja(sentido, x, None) for x in manual[i:]]
    parejas += [Pareja(sentido, None, x) for x in programa[j:]]
    return sorted(parejas, key=lambda x: x.manual if x.manual is not None else x.programa)


def filtrar(filas: list[Fila], sentido: str, desde: float | None, hasta: float | None) -> list[Fila]:
    return [f for f in filas if f.sentido == sentido
            and (f.hora is None or ((desde is None or f.hora >= desde) and (hasta is None or f.hora <= hasta)))]


def validar(programa: list[Fila], manual: list[Fila], sentidos: tuple[str, ...], tolerancia: float,
            desfase: float = 0.0, desde: float | None = None, hasta: float | None = None
            ) -> tuple[list[Metricas], list[Pareja]]:
    """Calcula las metricas por sentido. Si alguna fila manual no tiene hora, no se empareja."""
    manual = [Fila(f.linea, None if f.hora is None else f.hora + desfase, f.sentido) for f in manual]
    con_horas = all(f.hora is not None for f in manual)
    metricas, parejas = [], []
    for s in sentidos:
        m = filtrar(manual, s, desde, hasta)
        p = filtrar(programa, s, desde, hasta)
        if con_horas:
            ps = emparejar([f.hora for f in m], [f.hora for f in p], tolerancia, s)
            parejas += ps
            cuenta = {r: sum(1 for x in ps if x.resultado == r) for r in ("acierto", "perdido", "de mas")}
            metricas.append(Metricas(s, len(m), len(p), cuenta["acierto"], cuenta["perdido"], cuenta["de mas"]))
        else:
            metricas.append(Metricas(s, len(m), len(p)))
    total = Metricas("total", sum(x.manual for x in metricas), sum(x.programa for x in metricas))
    if con_horas:
        total.aciertos = sum(x.aciertos for x in metricas)
        total.perdidos = sum(x.perdidos for x in metricas)
        total.de_mas = sum(x.de_mas for x in metricas)
    return metricas + [total], sorted(parejas, key=lambda x: x.manual if x.manual is not None else x.programa)


def pct(v: float | None) -> str:
    """Error con signo y coma decimal: -10,0 %; '-' si no se puede calcular (manual = 0)."""
    return "-" if v is None else f"{v:+.1f} %".replace(".", ",")


def pct_simple(v: float | None) -> str:
    return "-" if v is None else f"{v:.1f} %".replace(".", ",")


def texto_reporte(metricas: list[Metricas], parejas: list[Pareja], tolerancia: float) -> str:
    lineas = ["=== Validacion contra conteo manual ===",
              f"{'Sentido':<8}{'Manual':>8}{'Programa':>10}{'Dif.':>7}{'Error':>10}"]
    for m in metricas:
        lineas.append(f"{m.sentido:<8}{m.manual:>8}{m.programa:>10}{m.diferencia:>+7}{pct(m.error_pct):>10}")
    if metricas[0].aciertos is None:
        lineas.append("(el conteo manual no tiene horas: solo se comparan los totales)")
        return "\n".join(lineas)
    lineas += ["", f"Emparejado por hora (tolerancia {tolerancia:g} s):".replace(".", ","),
               f"{'Sentido':<8}{'Aciertos':>9}{'Perdidos':>10}{'De mas':>8}{'Sensib.':>10}{'Precision':>11}"]
    for m in metricas:
        lineas.append(f"{m.sentido:<8}{m.aciertos:>9}{m.perdidos:>10}{m.de_mas:>8}"
                      f"{pct_simple(m.sensibilidad):>10}{pct_simple(m.precision):>11}")
    errores = [x for x in parejas if x.resultado != "acierto"]
    if errores:
        lineas += ["", "Cruces para revisar:"]
        for x in errores:
            hora = x.manual if x.manual is not None else x.programa
            que = "solo en el manual (perdido)" if x.resultado == "perdido" else "solo en el programa (de mas)"
            lineas.append(f"  {hora_texto(hora)}  {x.sentido:<6} {que}")
    return "\n".join(lineas)


def exportar(parejas: list[Pareja], ruta: Path) -> Path:
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with open(ruta, "w", newline="", encoding=CODIFICACION_CSV) as f:
        w = csv.writer(f, delimiter=SEPARADOR_CSV)
        w.writerow(["sentido", "hora_manual", "hora_programa", "diferencia_s", "resultado"])
        for x in parejas:
            dif = f"{x.programa - x.manual:.3f}".replace(".", ",") if x.resultado == "acierto" else ""
            w.writerow([x.sentido, hora_texto(x.manual) if x.manual is not None else "",
                        hora_texto(x.programa) if x.programa is not None else "", dif, x.resultado])
    return ruta


def main() -> int:
    p = argparse.ArgumentParser(description="Compara los cruces del programa con un conteo manual.")
    p.add_argument("--programa", required=True, help="CSV de cruces del contador (*_cruces.csv)")
    p.add_argument("--manual", required=True, help="CSV del conteo manual (hora;sentido)")
    p.add_argument("--sentidos", default=SENTIDOS, help="sentidos a comparar: entra,sale")
    p.add_argument("--tolerancia", type=float, default=TOLERANCIA_S, help="segundos para emparejar")
    p.add_argument("--desfase", type=float, default=0.0,
                   help="segundos a sumar a las horas del manual (si se conto con otro reloj)")
    p.add_argument("--desde", help="solo cruces desde esta hora (HH:MM:SS)")
    p.add_argument("--hasta", help="solo cruces hasta esta hora (HH:MM:SS)")
    p.add_argument("--exportar", help="CSV con el detalle de cada cruce (acierto, perdido, de mas)")
    args = p.parse_args()
    try:
        if args.tolerancia <= 0:
            raise ValueError("--tolerancia debe ser mayor que 0")
        sentidos = tuple(s.strip().lower() for s in args.sentidos.split(",") if s.strip())
        desde = parsear_hora(args.desde) if args.desde else None
        hasta = parsear_hora(args.hasta) if args.hasta else None
        programa = leer_cruces(Path(args.programa))
        manual = leer_cruces(Path(args.manual), hora_obligatoria=False)
    except (ValueError, OSError) as e:
        print(f"ERROR: {e}")
        return 1
    metricas, parejas = validar(programa, manual, sentidos, args.tolerancia, args.desfase, desde, hasta)
    print(texto_reporte(metricas, parejas, args.tolerancia))
    if args.exportar and parejas:
        print(f"\nDetalle guardado en: {exportar(parejas, Path(args.exportar))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
