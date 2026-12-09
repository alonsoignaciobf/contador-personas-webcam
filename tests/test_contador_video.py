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
def test_cuenta_los_cruces_del_video_sintetico(tmp_path, opcion, velocidad):
    # "cerca-tiempo-real" se comporta como la webcam: salta cuadros si la deteccion no
    # alcanza. Antes fallaba porque la primera deteccion de YOLO tarda varios segundos y
    # la primera persona cruzaba sin ser vista (ahora el modelo se precalienta).
    video = tmp_path / "video.mp4"
    correr("tests/video_sintetico.py", "--salida", str(video), *opcion)
    salida = correr("src/contador_personas.py", "--video", str(video), "--sin-ventana", "--sin-pdf",
                    "--modelo", str(MODELO), *velocidad)
    assert re.search(r"^Total: 3$", salida, re.M), salida
    assert re.search(r"^  entra: 2$", salida, re.M), salida
    assert re.search(r"^  sale: 1$", salida, re.M), salida
    # cada cruce se imprime con su hora HH:MM:SS.mmm
    assert len(re.findall(r"^\d\d:\d\d:\d\d\.\d{3}  id \d+  (entra|sale)", salida, re.M)) == 3, salida


@pytest.mark.skipif(not MODELO.exists(), reason="falta yolov8n.pt en la carpeta del proyecto")
@pytest.mark.parametrize("opcion", [[], ["--cerca"]], ids=["lejos", "cerca"])
def test_entrar_y_salir_sin_dejar_de_verse_cuenta_2(tmp_path, opcion):
    # caso de la prueba real del 9-12: quien entra y luego sale debe sumar 1 entra y 1 sale
    video = tmp_path / "video.mp4"
    correr("tests/video_sintetico.py", "--ida-vuelta", "--salida", str(video), *opcion)
    salida = correr("src/contador_personas.py", "--video", str(video), "--sin-ventana", "--sin-pdf",
                    "--modelo", str(MODELO))
    assert re.search(r"^Total: 2$", salida, re.M), salida
    assert re.search(r"^  entra: 1$", salida, re.M), salida
    assert re.search(r"^  sale: 1$", salida, re.M), salida
