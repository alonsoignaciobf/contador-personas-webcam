"""Prueba completa con YOLO: genera un video sintetico y corre el contador sobre el.

Necesita el modelo yolov8n.pt en la carpeta del proyecto (si no esta, la prueba
se salta). Tarda unos segundos porque corre el modelo de verdad.
"""

import re
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
MODELO = RAIZ / "yolov8n.pt"


def correr(*args: str) -> str:
    r = subprocess.run([sys.executable, *args], cwd=RAIZ, capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout


@pytest.mark.skipif(not MODELO.exists(), reason="falta yolov8n.pt en la carpeta del proyecto")
@pytest.mark.parametrize("opcion, velocidad", [([], []), (["--cerca"], []), (["--cerca"], ["--tiempo-real"])],
                         ids=["lejos", "cerca", "cerca-tiempo-real"])
def test_registra_entradas_y_ignora_salida_sin_entrada(tmp_path, opcion, velocidad):
    # El video tiene 2 personas que entran y 1 que solo sale (no entro antes): esa salida
    # se ignora. "cerca-tiempo-real" se comporta como la webcam: salta cuadros si la
    # deteccion no alcanza (por eso el modelo se precalienta antes de empezar).
    video = tmp_path / "video.mp4"
    correr("tests/video_sintetico.py", "--salida", str(video), *opcion)
    salida = correr("src/contador_personas.py", "--video", str(video), "--sin-ventana", "--sin-pdf",
                    "--modelo", str(MODELO), *velocidad)
    assert re.search(r"^Entraron: 2$", salida, re.M), salida
    assert re.search(r"^Salieron: 0$", salida, re.M), salida
    assert re.search(r"^Sin salida: 2$", salida, re.M), salida
    assert len(re.findall(r"^\d\d:\d\d:\d\d\.\d{3}  id \d+  sale  \(ignorado: sin entrada previa\)$",
                          salida, re.M)) == 1, salida


@pytest.mark.skipif(not MODELO.exists(), reason="falta yolov8n.pt en la carpeta del proyecto")
@pytest.mark.parametrize("opcion", [[], ["--cerca"]], ids=["lejos", "cerca"])
def test_entrar_y_salir_registra_hora_de_salida_y_demora(tmp_path, opcion):
    # caso de la prueba real del 9-12: quien entra y luego sale queda en una sola fila
    # con su hora de entrada, su hora de salida y la demora. Sin --tiempo-real la demora
    # depende de lo rapido que el PC procese el video, por eso solo se pide que sea > 0.
    video = tmp_path / "video.mp4"
    correr("tests/video_sintetico.py", "--ida-vuelta", "--salida", str(video), *opcion)
    salida = correr("src/contador_personas.py", "--video", str(video), "--sin-ventana", "--sin-pdf",
                    "--modelo", str(MODELO))
    assert re.search(r"^Entraron: 1$", salida, re.M), salida
    assert re.search(r"^Salieron: 1$", salida, re.M), salida
    fila = re.search(r"^ +1\. id \d+  entra \d\d:\d\d:\d\d\.\d{3}  sale \d\d:\d\d:\d\d\.\d{3}  "
                     r"(\d+):(\d\d):(\d\d),(\d)$", salida, re.M)
    assert fila, salida
    assert sum(int(g) for g in fila.groups()) > 0, salida


def leer_csv(carpeta: Path, cruces: bool = False) -> list[dict]:
    (ruta,) = carpeta.glob("*_cruces.csv" if cruces else "reporte_*[0-9].csv")
    lineas = ruta.read_text(encoding="utf-8-sig").splitlines()
    cab = lineas[0].split(";")
    return [dict(zip(cab, f.split(";"))) for f in lineas[1:]]


@pytest.mark.skipif(not MODELO.exists(), reason="falta yolov8n.pt en la carpeta del proyecto")
@pytest.mark.parametrize("opcion", [[], ["--cerca"]], ids=["lejos", "cerca"])
def test_cada_persona_queda_con_su_dorsal_aunque_el_marcador_se_tape_en_la_linea(tmp_path, opcion):
    # en el video el marcador se tapa cerca de la linea: el dorsal sale de lo leido antes y despues.
    # A (7) y D (25) entran; B (12) solo sale y se ignora.
    video = tmp_path / "video.mp4"
    correr("tests/video_sintetico.py", "--marcadores", "--salida", str(video), *opcion)
    correr("src/contador_personas.py", "--video", str(video), "--sin-ventana", "--sin-pdf", "--exportar",
           "--carpeta", str(tmp_path), "--modelo", str(MODELO))
    assert [f["dorsal"] for f in leer_csv(tmp_path)] == ["7", "25"]


@pytest.mark.skipif(not MODELO.exists(), reason="falta yolov8n.pt en la carpeta del proyecto")
def test_entrada_y_salida_de_la_misma_persona_con_dorsal(tmp_path):
    video = tmp_path / "video.mp4"
    correr("tests/video_sintetico.py", "--marcadores", "--ida-vuelta", "--salida", str(video))
    correr("src/contador_personas.py", "--video", str(video), "--sin-ventana", "--sin-pdf", "--exportar",
           "--carpeta", str(tmp_path), "--modelo", str(MODELO))
    (fila,) = leer_csv(tmp_path)
    assert fila["dorsal"] == "7" and fila["hora_salida"] and fila["demora_s"]

