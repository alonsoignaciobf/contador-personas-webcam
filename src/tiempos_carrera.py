"""E8: tiempos de carrera desde el disparo (gun time) por dorsal, con revision manual.

Idea:
  - En la META corre el contador con --exportar: cada cruce queda con su hora y el
    dorsal leido (ArUco). Ese CSV de cruces es la entrada --meta.
  - La hora del disparo se anota con conteo_manual.py (tecla d) en el MISMO PC, o se
    escribe a mano con --disparo. Si 3K y 6K largan a distinta hora: --disparo 3K=...,6K=...
  - Opcional: una camara en la SALIDA (--salida, otro CSV de cruces) da el tiempo neto
    (desde que cada uno cruzo la salida). Las dos camaras deben usar el mismo reloj: el
    mismo PC, o dos PC sincronizados por internet; si no, corregir con --desfase-salida.
  - Tiempo oficial = hora de llegada - hora del disparo de su distancia.
  - La categoria y la distancia salen de la tabla de inscritos (marcador;dorsal;categoria;
    distancia), no de la imagen.

Grupos y revision manual (el CSV de meta se puede corregir a mano y volver a correr):
  - Fila con hora pero SIN dorsal (no se leyo el marcador): va a la lista de revision.
    Se arregla escribiendo el dorsal en esa fila del CSV.
  - Fila con dorsal pero SIN hora (se sabe quien llego y en que orden, pero no se registro
    su cruce, p. ej. iba tapado en un grupo): la hora se ESTIMA interpolando entre la
    fila anterior y la siguiente que si tienen hora, segun el orden del archivo. Queda
    marcada "hora estimada" y tambien sale en la revision.
  - Dorsal repetido (cruzo dos veces) se queda con la primera llegada; las demas a revision.
  - Dorsal que no esta inscrito, o llegada antes del disparo: a revision.

Uso:
    python src/tiempos_carrera.py --meta reportes/reporte_..._cruces.csv --disparo 10:00:00
    python src/tiempos_carrera.py --meta meta.csv --disparo 3K=10:00:00,6K=10:15:00 --inscritos data/inscritos.csv
    python src/tiempos_carrera.py --meta meta.csv --disparo-csv reportes/conteo_manual_....csv --inscritos ...
    python src/tiempos_carrera.py --meta meta.csv --salida salida.csv --disparo 10:00:00
Guarda en reportes/: tiempos_<fecha>.csv, tiempos_<fecha>_revision.csv y tiempos_<fecha>.pdf.
"""

import argparse
import csv
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from cruces_csv import CODIFICACION_CSV, SEPARADOR_CSV, Fila, hora_texto, leer_cruces, parsear_hora, \
    tiempo_texto

# --- Constantes ajustables ---
SENTIDO_META = "entra"          # sentido de la linea de meta que cuenta como llegada
SENTIDO_SALIDA = "entra"        # sentido de la linea de salida que cuenta como partida
DISTANCIA_UNICA = "general"     # nombre de la distancia cuando no hay tabla de inscritos
CARPETA = "reportes"

# estados de una llegada
LEIDO = "leido"
ESTIMADA = "hora estimada"


@dataclass
class Inscrito:
    dorsal: str
    categoria: str = ""
    distancia: str = DISTANCIA_UNICA


@dataclass
class Llegada:
    """Una fila de la meta ya procesada."""
    linea: int                       # fila del CSV de meta (para corregirla a mano)
    dorsal: str
    hora: float | None               # llegada, s desde medianoche (puede ser estimada)
    estado: str = LEIDO              # leido / hora estimada
    inscrito: Inscrito | None = None
    tiempo: float | None = None      # oficial (desde el disparo)
    neto: float | None = None        # desde que cruzo la salida (si hay camara de salida)
    posicion: int | None = None
    pos_categoria: int | None = None
    motivo: str = ""                 # por que va a revision ("" si no)


@dataclass
class Resultado:
    llegadas: list[Llegada]                  # todas, en orden del archivo
    sin_llegada: list[Inscrito] = field(default_factory=list)

    def clasificados(self, distancia: str) -> list[Llegada]:
        return sorted((x for x in self.llegadas if x.posicion and x.inscrito.distancia == distancia),
                      key=lambda x: x.posicion)

    def revision(self) -> list[Llegada]:
        return [x for x in self.llegadas if x.motivo or x.estado != LEIDO]

    @property
    def hay_neto(self) -> bool:
        return any(x.neto is not None for x in self.llegadas)

    def distancias(self) -> list[str]:
        return sorted({x.inscrito.distancia for x in self.llegadas if x.posicion})


def cargar_inscritos(ruta: Path) -> dict[str, Inscrito]:
    """CSV ; utf-8-sig con columna 'dorsal' y, opcionales, 'categoria' y 'distancia'
    (puede ser la misma tabla de dorsales.py, con la columna 'marcador')."""
    tabla: dict[str, Inscrito] = {}
    with open(ruta, newline="", encoding=CODIFICACION_CSV) as f:
        lector = csv.DictReader(f, delimiter=SEPARADOR_CSV)
        if not lector.fieldnames or "dorsal" not in lector.fieldnames:
            raise ValueError(f"{ruta}: falta la columna 'dorsal' (separador ';')")
        for n, d in enumerate(lector, start=2):
            dorsal = (d.get("dorsal") or "").strip()
            if not dorsal:
                continue
            if dorsal in tabla:
                raise ValueError(f"{ruta}: el dorsal {dorsal} esta repetido (fila {n})")
            tabla[dorsal] = Inscrito(dorsal, (d.get("categoria") or "").strip(),
                                     (d.get("distancia") or "").strip() or DISTANCIA_UNICA)
    return tabla


def parsear_disparos(texto: str) -> dict[str, float]:
    """'10:00:00' -> {'general': ...}; '3K=10:00:00,6K=10:15:00,5' -> {'3K': ..., '6K': ...}."""
    disparos = {}
    for parte in re.split(r",\s*(?=[^,=:]+=)", texto):     # la coma decimal de la hora no separa
        if "=" in parte:
            nombre, hora = parte.split("=", 1)
            disparos[nombre.strip()] = parsear_hora(hora)
        else:
            disparos[DISTANCIA_UNICA] = parsear_hora(parte)
    return disparos


def disparos_desde_csv(ruta: Path) -> dict[str, float]:
    """Toma las marcas 'disparo' de un CSV de conteo_manual.py. La columna nota dice la
    distancia (ej. 3K); sin nota es la distancia unica."""
    disparos = {}
    for f in leer_cruces(ruta):
        if f.sentido == "disparo":
            disparos.setdefault(f.nota or DISTANCIA_UNICA, f.hora)    # si hay dos, vale la primera
    if not disparos:
        raise ValueError(f"{ruta}: no hay ninguna marca 'disparo'")
    return disparos


def interpolar_horas(llegadas: list[Llegada]) -> None:
    """Estima la hora de las filas sin hora segun el orden: reparte parejo entre la fila
    anterior y la siguiente que tienen hora. Si solo hay vecino de un lado, usa esa hora."""
    i = 0
    while i < len(llegadas):
        if llegadas[i].hora is not None:
            i += 1
            continue
        j = i
        while j < len(llegadas) and llegadas[j].hora is None:
            j += 1                                            # filas i..j-1 sin hora
        antes = llegadas[i - 1].hora if i > 0 else None
        despues = llegadas[j].hora if j < len(llegadas) else None
        for k in range(i, j):
            if antes is not None and despues is not None:
                llegadas[k].hora = antes + (despues - antes) * (k - i + 1) / (j - i + 1)
            else:
                llegadas[k].hora = antes if antes is not None else despues
            if llegadas[k].hora is not None:
                llegadas[k].estado = ESTIMADA
        i = j


def calcular(meta: list[Fila], disparos: dict[str, float], inscritos: dict[str, Inscrito] | None = None,
             salida: list[Fila] | None = None, sentido_meta: str = SENTIDO_META,
             sentido_salida: str = SENTIDO_SALIDA, desfase_salida: float = 0.0) -> Resultado:
    """Arma la clasificacion. Las filas de meta sin sentido se aceptan (agregadas a mano)."""
    llegadas = [Llegada(f.linea, f.dorsal, f.hora, f"{ESTIMADA} ({f.metodo})" if f.metodo else LEIDO)
                for f in meta if f.sentido in (sentido_meta, "")]
    interpolar_horas(llegadas)
    partidas: dict[str, float] = {}
    for f in salida or []:
        if f.sentido == sentido_salida and f.dorsal and f.hora is not None:
            partidas.setdefault(f.dorsal, f.hora + desfase_salida)   # primer cruce de la salida

    vistos: set[str] = set()
    for x in llegadas:
        if x.hora is None:
            x.motivo = "sin hora y sin vecinos con hora"
        elif not x.dorsal:
            x.motivo = "sin dorsal (escribirlo en el CSV de meta)"
        elif x.dorsal in vistos:
            x.motivo = "dorsal repetido (vale la primera llegada)"
        elif inscritos is not None and x.dorsal not in inscritos:
            x.motivo = "dorsal no inscrito"
        else:
            x.inscrito = inscritos[x.dorsal] if inscritos is not None else Inscrito(x.dorsal)
            disparo = disparos.get(x.inscrito.distancia)
            if disparo is None:
                x.motivo = f"sin hora de disparo para '{x.inscrito.distancia}'"
            elif x.hora < disparo:
                x.motivo = "llego antes del disparo"
            else:
                x.tiempo = x.hora - disparo
                if x.dorsal in partidas:
                    x.neto = x.hora - partidas[x.dorsal]
        if x.dorsal:
            vistos.add(x.dorsal)
        if x.motivo:
            x.inscrito = None

    validas = [x for x in llegadas if x.tiempo is not None]
    for distancia in {x.inscrito.distancia for x in validas}:
        orden = sorted((x for x in validas if x.inscrito.distancia == distancia), key=lambda x: x.tiempo)
        por_cat: dict[str, int] = {}
        for pos, x in enumerate(orden, 1):
            x.posicion = pos
            por_cat[x.inscrito.categoria] = por_cat.get(x.inscrito.categoria, 0) + 1
            x.pos_categoria = por_cat[x.inscrito.categoria]
    llegaron = {x.dorsal for x in validas}
    sin_llegada = [i for d, i in (inscritos or {}).items() if d not in llegaron]
    return Resultado(llegadas, sin_llegada)


def _txt(v: float | None, f) -> str:
    return "" if v is None else f(v)


def texto_resultado(r: Resultado) -> str:
    lineas = []
    for d in r.distancias():
        neto = f" {'Neto':>11}" if r.hay_neto else ""
        lineas += [f"=== Clasificacion {d} ===",
                   f"{'Pos':>4} {'Dorsal':>7} {'Categoria':<12} {'Pos.cat':>7} {'Llegada':>13} {'Tiempo':>11}"
                   f"{neto}  Estado"]
        for x in r.clasificados(d):
            neto = f" {_txt(x.neto, tiempo_texto):>11}" if r.hay_neto else ""
            lineas.append(f"{x.posicion:>4} {x.dorsal:>7} {x.inscrito.categoria:<12} {x.pos_categoria:>7} "
                          f"{hora_texto(x.hora):>13} {tiempo_texto(x.tiempo):>11}{neto}  {x.estado}")
        lineas.append("")
    if not r.distancias():
        lineas += ["(nadie clasificado)", ""]
    rev = r.revision()
    lineas.append(f"Para revisar a mano: {len(rev)}")
    for x in rev:
        lineas.append(f"  fila {x.linea:>4}  {_txt(x.hora, hora_texto):>13}  dorsal '{x.dorsal}'  "
                      f"{x.motivo or x.estado}")
    if r.sin_llegada:
        lineas.append(f"Inscritos sin llegada registrada: {len(r.sin_llegada)} "
                      f"({', '.join(i.dorsal for i in r.sin_llegada[:20])}{' ...' if len(r.sin_llegada) > 20 else ''})")
    return "\n".join(lineas)


def exportar_csv(r: Resultado, ruta: Path) -> tuple[Path, Path]:
    """Clasificacion (una fila por corredor) y lista de revision, para Excel en espanol."""
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    coma = lambda v: f"{v:.1f}".replace(".", ",")  # noqa: E731
    with open(ruta, "w", newline="", encoding=CODIFICACION_CSV) as f:
        w = csv.writer(f, delimiter=SEPARADOR_CSV)
        w.writerow(["distancia", "posicion", "dorsal", "categoria", "pos_categoria", "hora_llegada",
                    "tiempo", "tiempo_s", "tiempo_neto", "estado"])
        for d in r.distancias():
            for x in r.clasificados(d):
                w.writerow([d, x.posicion, x.dorsal, x.inscrito.categoria, x.pos_categoria, hora_texto(x.hora),
                            tiempo_texto(x.tiempo), coma(x.tiempo), _txt(x.neto, tiempo_texto), x.estado])
    ruta_rev = ruta.with_name(ruta.stem + "_revision.csv")
    with open(ruta_rev, "w", newline="", encoding=CODIFICACION_CSV) as f:
        w = csv.writer(f, delimiter=SEPARADOR_CSV)
        w.writerow(["fila_meta", "hora", "dorsal", "motivo"])
        for x in r.revision():
            w.writerow([x.linea, _txt(x.hora, hora_texto), x.dorsal, x.motivo or x.estado])
        for i in r.sin_llegada:
            w.writerow(["", "", i.dorsal, "inscrito sin llegada registrada"])
    return ruta, ruta_rev


def main() -> int:
    p = argparse.ArgumentParser(description="Tiempos de carrera desde el disparo, por dorsal.")
    p.add_argument("--meta", required=True, help="CSV de cruces de la camara de meta (*_cruces.csv)")
    p.add_argument("--disparo", help="hora del disparo HH:MM:SS[,mmm] o por distancia: 3K=...,6K=...")
    p.add_argument("--disparo-csv", help="CSV de conteo_manual.py con la marca 'disparo' (nota = distancia)")
    p.add_argument("--inscritos", help="CSV con dorsal;categoria;distancia (puede incluir 'marcador')")
    p.add_argument("--salida", help="CSV de cruces de la camara de salida (para el tiempo neto)")
    p.add_argument("--desfase-salida", type=float, default=0.0,
                   help="segundos a sumar a las horas de la salida para llevarlas al reloj de la meta")
    p.add_argument("--sentido-meta", default=SENTIDO_META, help="sentido que cuenta como llegada")
    p.add_argument("--sentido-salida", default=SENTIDO_SALIDA, help="sentido que cuenta como partida")
    p.add_argument("--carpeta", default=CARPETA, help="carpeta para CSV y PDF")
    p.add_argument("--sin-pdf", action="store_true", help="no genera el PDF")
    p.add_argument("--nota", action="append", default=[], help="texto en el encabezado del PDF (repetible)")
    args = p.parse_args()
    try:
        if not args.disparo and not args.disparo_csv:
            raise ValueError("falta la hora del disparo: --disparo o --disparo-csv")
        disparos = parsear_disparos(args.disparo) if args.disparo else disparos_desde_csv(Path(args.disparo_csv))
        inscritos = cargar_inscritos(Path(args.inscritos)) if args.inscritos else None
        if inscritos is None and set(disparos) != {DISTANCIA_UNICA}:
            raise ValueError("con disparos por distancia hace falta --inscritos (dice la distancia de cada dorsal)")
        meta = leer_cruces(Path(args.meta), hora_obligatoria=False)
        salida = leer_cruces(Path(args.salida)) if args.salida else None
    except (ValueError, OSError) as e:
        print(f"ERROR: {e}")
        return 1
    r = calcular(meta, disparos, inscritos, salida, args.sentido_meta.lower(), args.sentido_salida.lower(),
                 args.desfase_salida)
    print("Disparo: " + ", ".join(f"{d} {hora_texto(h)}" for d, h in sorted(disparos.items())))
    print(texto_resultado(r))
    base = Path(args.carpeta) / f"tiempos_{datetime.now():%Y-%m-%d_%H-%M-%S}.csv"
    ruta, ruta_rev = exportar_csv(r, base)
    print(f"\nClasificacion: {ruta}\nRevision: {ruta_rev}")
    if not args.sin_pdf:
        from reporte_tiempos import generar_pdf_tiempos
        print(f"PDF: {generar_pdf_tiempos(r, disparos, base.with_suffix('.pdf'), args.nota)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
