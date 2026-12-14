"""Pruebas del conteo manual: marcas con hora, deshacer y el CSV (sin teclado real)."""
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from conteo_manual import ConteoManual
from cruces_csv import leer_cruces

RAIZ = Path(__file__).resolve().parents[1]


def test_marcar_deshacer_y_csv(tmp_path):
    c = ConteoManual(tmp_path / "m.csv", nota="puerta")
    c.marcar("entra", datetime(2026, 12, 15, 10, 0, 1, 250000))
    c.marcar("sale", datetime(2026, 12, 15, 10, 0, 5))
    c.marcar("sale", datetime(2026, 12, 15, 10, 0, 6))
    c.deshacer()
    assert c.totales() == {"entra": 1, "sale": 1, "disparo": 0}
    filas = leer_cruces(tmp_path / "m.csv")
    assert [(f.hora, f.sentido, f.nota) for f in filas] == [(36001.25, "entra", "puerta"), (36005.0, "sale", "puerta")]


def test_programa_con_teclas_por_entrada_estandar(tmp_path):
    ruta = tmp_path / "m.csv"
    r = subprocess.run([sys.executable, "src/conteo_manual.py", "--salida", str(ruta)], cwd=RAIZ,
                       input="e\ne\ns\nz\nx\nd\nq\ne\n", capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    assert "Total: entra 2  sale 0  disparo 1" in r.stdout          # la e despues de q no cuenta
    assert [f.sentido for f in leer_cruces(ruta)] == ["entra", "entra", "disparo"]
