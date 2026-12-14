"""Pruebas de tiempos de carrera (E8) con llegadas sinteticas."""
import subprocess
import sys
from pathlib import Path

import pytest
from pypdf import PdfReader

from cruces_csv import Fila, parsear_hora
from tiempos_carrera import ESTIMADA, Inscrito, calcular, interpolar_horas, Llegada, parsear_disparos

RAIZ = Path(__file__).resolve().parents[1]
H = parsear_hora
INSCRITOS = {"7": Inscrito("7", "M20-29", "3K"), "12": Inscrito("12", "F20-29", "3K"),
             "25": Inscrito("25", "M20-29", "3K"), "40": Inscrito("40", "M30-39", "6K"),
             "41": Inscrito("41", "M30-39", "6K")}
DISPAROS = {"3K": H("10:00:00"), "6K": H("10:15:00")}


def meta(*filas):
    return [Fila(i, H(h) if h else None, s, "", d) for i, (h, s, d) in enumerate(filas, 2)]


def test_parsear_disparos():
    assert parsear_disparos("10:00:00") == {"general": 36000}
    assert parsear_disparos("3K=10:00:00, 6K=10:15:00,5") == {"3K": 36000, "6K": 36900.5}


def test_interpolar_por_orden_entre_vecinos():
    ll = [Llegada(1, "a", 100.0), Llegada(2, "b", None), Llegada(3, "c", None), Llegada(4, "d", 106.0),
          Llegada(5, "e", None)]
    interpolar_horas(ll)
    assert [x.hora for x in ll] == [100, 102, 104, 106, 106]
    assert [x.estado for x in ll] == ["leido", ESTIMADA, ESTIMADA, "leido", ESTIMADA]


def test_clasificacion_por_distancia_y_categoria():
    r = calcular(meta(("10:20:00", "entra", "25"), ("10:21:30", "entra", "7"), ("10:22:00", "entra", "12"),
                      ("10:40:00", "entra", "41"), ("10:50:00", "sale", "40")), DISPAROS, INSCRITOS)
    tres = r.clasificados("3K")
    assert [(x.dorsal, x.posicion, x.pos_categoria) for x in tres] == [("25", 1, 1), ("7", 2, 2), ("12", 3, 1)]
    assert tres[0].tiempo == 20 * 60
    (seis,) = r.clasificados("6K")
    assert seis.dorsal == "41" and seis.tiempo == 25 * 60                 # desde el disparo del 6K
    assert [i.dorsal for i in r.sin_llegada] == ["40"]                    # su cruce era "sale": no cuenta


def test_casos_que_van_a_revision():
    r = calcular(meta(("10:20:00", "entra", "7"), ("10:20:02", "entra", ""), ("", "", "12"),
                      ("10:20:06", "entra", "25"), ("10:21:00", "entra", "7"), ("10:21:01", "entra", "99"),
                      ("09:59:00", "entra", "41")), DISPAROS, INSCRITOS)
    motivos = {x.linea: x.motivo or x.estado for x in r.revision()}
    assert motivos == {3: "sin dorsal (escribirlo en el CSV de meta)", 4: ESTIMADA,
                       6: "dorsal repetido (vale la primera llegada)", 7: "dorsal no inscrito",
                       8: "llego antes del disparo"}
    doce = next(x for x in r.llegadas if x.dorsal == "12")
    assert doce.hora == pytest.approx(H("10:20:04")) and doce.posicion == 2   # entre 10:20:02 y 10:20:06
    assert [x.dorsal for x in r.clasificados("3K")] == ["7", "12", "25"]


def test_tiempo_neto_con_camara_de_salida():
    salida = [Fila(2, H("10:00:20"), "entra", "", "7"), Fila(3, H("10:00:50"), "entra", "", "7")]
    r = calcular(meta(("10:20:00", "entra", "7")), {"general": H("10:00:00")}, None, salida,
                 desfase_salida=1.0)
    (x,) = r.clasificados("general")
    assert x.tiempo == 1200 and x.neto == pytest.approx(1200 - 21)       # primer cruce + desfase


def test_programa_completo_con_disparo_del_conteo_manual(tmp_path):
    (tmp_path / "meta.csv").write_text("n;fecha;hora;id;sentido;dorsal\n1;x;10:20:00,0;1;entra;7\n"
                                       "2;x;10:20:03,0;2;entra;\n;;;;;12\n3;x;10:21:00,0;3;entra;25\n",
                                       encoding="utf-8-sig")
    (tmp_path / "disparo.csv").write_text("n;fecha;hora;sentido;nota\n1;x;10:00:00,500;disparo;3K\n",
                                          encoding="utf-8-sig")
    (tmp_path / "ins.csv").write_text("marcador;dorsal;categoria;distancia\n7;7;M20-29;3K\n12;12;F20-29;3K\n"
                                      "25;25;M20-29;3K\n", encoding="utf-8-sig")
    r = subprocess.run([sys.executable, "src/tiempos_carrera.py", "--meta", str(tmp_path / "meta.csv"),
                        "--disparo-csv", str(tmp_path / "disparo.csv"), "--inscritos", str(tmp_path / "ins.csv"),
                        "--carpeta", str(tmp_path / "out"), "--nota", "Ilustracion referencial"],
                       cwd=RAIZ, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "Para revisar a mano: 2" in r.stdout
    (clasif,) = (tmp_path / "out").glob("tiempos_*[0-9].csv")
    lineas = clasif.read_text(encoding="utf-8-sig").splitlines()
    assert lineas[1] == "3K;1;7;M20-29;1;10:20:00,000;0:19:59,5;1199,5;;leido"
    assert lineas[2].startswith("3K;2;12;F20-29;1;10:20:31,500;0:20:31,0;")   # entre 10:20:03 y 10:21:00
    (pdf,) = (tmp_path / "out").glob("*.pdf")
    texto = "".join(p.extract_text() for p in PdfReader(pdf).pages)
    assert "Clasificación 3K" in texto and "sin dorsal" in texto and "Ilustracion referencial" in texto


def test_disparos_por_distancia_sin_inscritos_es_error(tmp_path):
    (tmp_path / "meta.csv").write_text("hora;sentido;dorsal\n10:20:00;entra;7\n", encoding="utf-8-sig")
    r = subprocess.run([sys.executable, "src/tiempos_carrera.py", "--meta", str(tmp_path / "meta.csv"),
                        "--disparo", "3K=10:00:00", "--sin-pdf", "--carpeta", str(tmp_path)],
                       cwd=RAIZ, capture_output=True, text=True, timeout=60)
    assert r.returncode == 1 and "hace falta --inscritos" in r.stdout
