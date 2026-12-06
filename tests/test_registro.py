"""Pruebas del registro de eventos con horas sinteticas."""
import csv
from datetime import datetime

from registro import RegistroEventos, hora_ms, inicio_intervalo

BASE = datetime(2026, 12, 7, 10, 0, 0)


def t(h, m, s=0, ms=0):
    return BASE.replace(hour=h, minute=m, second=s, microsecond=ms * 1000)


def registro_ejemplo():
    r = RegistroEventos(("entra", "sale"))
    r.agregar(1, "entrada", "entra", t(10, 2, 5, 123))
    r.agregar(2, "entrada", "entra", t(10, 14, 59, 999))
    r.agregar(3, "entrada", "sale", t(10, 15, 0, 0))
    r.agregar(4, "entrada", "entra", t(10, 47, 30, 500))
    return r


def test_hora_con_milisegundos():
    assert hora_ms(t(9, 5, 7, 42)) == "09:05:07.042"


def test_inicio_intervalo():
    assert inicio_intervalo(t(10, 37, 12), 15) == t(10, 30)
    assert inicio_intervalo(t(10, 14, 59, 999), 15) == t(10, 0)
    assert inicio_intervalo(t(23, 59), 60) == t(23, 0)


def test_resumen_totales_y_direcciones():
    r = registro_ejemplo().resumen(15)
    assert r.total == 4
    assert r.por_direccion == {"entra": 3, "sale": 1}
    assert r.primer_cruce == t(10, 2, 5, 123) and r.ultimo_cruce == t(10, 47, 30, 500)


def test_resumen_por_intervalo_omite_intervalos_vacios():
    filas = registro_ejemplo().resumen(15).por_intervalo
    assert [(ini.strftime("%H:%M"), fin.strftime("%H:%M"), c) for ini, fin, c in filas] == [
        ("10:00", "10:15", {"entra": 2, "sale": 0}),
        ("10:15", "10:30", {"entra": 0, "sale": 1}),
        ("10:45", "11:00", {"entra": 1, "sale": 0}),
    ]


def test_resumen_vacio():
    r = RegistroEventos(("entra", "sale")).resumen()
    assert r.total == 0 and r.por_direccion == {"entra": 0, "sale": 0} and r.por_intervalo == []
    assert "(sin cruces)" in RegistroEventos().texto_resumen()


def test_ultimos_mas_reciente_primero():
    assert [e.id for e in registro_ejemplo().ultimos(2)] == [4, 3]


def test_dorsal_vacio_por_defecto():
    assert registro_ejemplo().eventos[0].dorsal == ""


def test_texto_resumen():
    texto = registro_ejemplo().texto_resumen(15)
    assert "Total: 4" in texto and "entra: 3" in texto and "10:00-10:15  total 2" in texto


def test_exportar_csv_para_excel_en_espanol(tmp_path):
    ruta = registro_ejemplo().exportar_csv(tmp_path / "sub" / "cruces.csv")
    crudo = ruta.read_bytes()
    assert crudo.startswith(b"\xef\xbb\xbf")  # BOM de utf-8-sig
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        filas = list(csv.reader(f, delimiter=";"))
    assert filas[0] == ["id", "linea", "direccion", "fecha", "hora", "dorsal"]
    assert filas[1] == ["1", "entrada", "entra", "2026-12-07", "10:02:05,123", ""]
    assert len(filas) == 5
