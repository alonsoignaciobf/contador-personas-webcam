"""Pruebas de la validacion contra conteo manual con cruces sinteticos."""
import subprocess
import sys
from pathlib import Path

import pytest

from cruces_csv import Fila
from validar_conteo import emparejar, texto_reporte, validar

RAIZ = Path(__file__).resolve().parents[1]


def filas(*pares):
    return [Fila(i, h, s) for i, (h, s) in enumerate(pares, 2)]


def test_emparejar_separa_errores_que_se_compensan():
    # manual: 100, 200, 300. programa: 101 (acierto), 250 (de mas), 299 (acierto). Falta 200.
    ps = emparejar([100, 200, 300], [101, 250, 299], tolerancia=2)
    assert [(p.manual, p.programa, p.resultado) for p in ps] == [
        (100, 101, "acierto"), (200, None, "perdido"), (None, 250, "de mas"), (300, 299, "acierto")]


def test_emparejar_usa_cada_hora_una_vez():
    ps = emparejar([100, 101], [100.5], tolerancia=2)
    assert sorted(p.resultado for p in ps) == ["acierto", "perdido"]


def test_metricas_por_sentido_y_total():
    manual = filas((100, "entra"), (200, "entra"), (300, "sale"), (400, "entra"))
    programa = filas((101, "entra"), (250, "entra"), (301, "sale"), (399, "entra"), (500, "sale"))
    m, parejas = validar(programa, manual, ("entra", "sale"), tolerancia=2)
    entra, sale, total = m
    assert (entra.manual, entra.programa, entra.aciertos, entra.perdidos, entra.de_mas) == (3, 3, 2, 1, 1)
    assert entra.error_pct == 0 and entra.sensibilidad == pytest.approx(66.67, abs=0.01)
    assert (sale.manual, sale.programa, sale.diferencia, sale.error_pct) == (1, 2, 1, 100.0)
    assert (total.manual, total.programa, total.aciertos, total.perdidos, total.de_mas) == (4, 5, 3, 1, 2)
    assert total.precision == 60.0
    texto = texto_reporte(m, parejas, 2)
    assert "entra          3         3     +0    +0,0 %" in texto
    assert "solo en el manual (perdido)" in texto


def test_desfase_y_ventana_de_horas():
    manual = filas((95, "entra"), (195, "entra"), (1000, "entra"))      # reloj del manual 5 s atrasado
    programa = filas((100, "entra"), (200, "entra"))
    m, _ = validar(programa, manual, ("entra",), tolerancia=1, desfase=5, hasta=500)
    assert (m[0].manual, m[0].aciertos, m[0].perdidos, m[0].de_mas) == (2, 2, 0, 0)


def test_manual_sin_horas_solo_totales():
    manual = [Fila(2, None, "entra"), Fila(3, None, "entra")]
    m, parejas = validar(filas((100, "entra")), manual, ("entra", "sale"), tolerancia=2)
    assert m[0].aciertos is None and parejas == []
    assert m[0].error_pct == -50.0 and m[1].error_pct is None          # sale: manual 0
    assert "solo se comparan los totales" in texto_reporte(m, parejas, 2)


def test_programa_completo(tmp_path):
    (tmp_path / "p.csv").write_text("n;fecha;hora;id;sentido;dorsal\n1;x;10:00:01,0;1;entra;\n"
                                    "2;x;10:00:30,0;2;sale;\n", encoding="utf-8-sig")
    (tmp_path / "m.csv").write_text("hora;sentido\n10:00:02;entra\n10:00:40;sale\n", encoding="utf-8-sig")
    r = subprocess.run([sys.executable, "src/validar_conteo.py", "--programa", str(tmp_path / "p.csv"),
                        "--manual", str(tmp_path / "m.csv"), "--exportar", str(tmp_path / "d.csv")],
                       cwd=RAIZ, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "total          2         2     +0    +0,0 %" in r.stdout
    detalle = (tmp_path / "d.csv").read_text(encoding="utf-8-sig").splitlines()
    assert detalle[0] == "sentido;hora_manual;hora_programa;diferencia_s;resultado"
    assert detalle[1] == "entra;10:00:02,000;10:00:01,000;-1,000;acierto"
    assert len(detalle) == 4                                            # acierto, perdido y de mas


def test_emparejar_busca_la_mayor_cantidad_de_parejas():
    # emparejar primero la mas cercana (11 con 10,9) dejaria al 10 sin pareja: en orden salen 2
    ps = emparejar([10, 11], [10.9, 12.5], tolerancia=1.6)
    assert [(p.manual, p.programa) for p in ps] == [(10, 10.9), (11, 12.5)]


def test_emparejar_entre_iguales_elige_menor_diferencia():
    ps = emparejar([40.5, 65, 66, 67, 68], [41.2, 65.9, 66.4, 69], tolerancia=2)
    assert [p.resultado for p in ps].count("acierto") == 4
    assert [p.manual for p in ps if p.resultado == "perdido"] == [65]   # 66-65,9 y 67-66,4 suman menos


def test_emparejar_listas_vacias():
    assert emparejar([], [], 2) == []
    assert [p.resultado for p in emparejar([1.0], [], 2)] == ["perdido"]
