"""Pruebas del registro por persona (entrada, salida, demora) con horas sinteticas."""
import csv
from datetime import datetime, timedelta

from registro import RegistroPersonas, demora_texto, hora_ms

BASE = datetime(2026, 12, 7, 10, 0, 0)


def t(h, m, s=0, ms=0):
    return BASE.replace(hour=h, minute=m, second=s, microsecond=ms * 1000)


def registro_ejemplo():
    r = RegistroPersonas(("entra", "sale"))
    r.agregar(1, "entra", t(10, 2, 5, 123))
    r.agregar(2, "entra", t(10, 3, 0, 0))
    r.agregar(1, "sale", t(10, 4, 10, 623))     # id 1 se demora 2 min 5,5 s
    r.agregar(9, "sale", t(10, 5, 0, 0))        # sale sin haber entrado: se ignora
    return r


def test_hora_con_milisegundos():
    assert hora_ms(t(9, 5, 7, 42)) == "09:05:07.042"


def test_demora_texto():
    assert demora_texto(timedelta(minutes=2, seconds=5, milliseconds=500)) == "0:02:05,5"
    assert demora_texto(timedelta(hours=1, seconds=3, milliseconds=99)) == "1:00:03,0"
    assert demora_texto(timedelta(seconds=4.2)) == "0:00:04,2"      # sin error de redondeo


def test_entrada_y_salida_de_la_misma_persona():
    v = registro_ejemplo().visitas[0]
    assert (v.id, v.entrada, v.salida) == (1, t(10, 2, 5, 123), t(10, 4, 10, 623))
    assert v.demora == timedelta(minutes=2, seconds=5, milliseconds=500)
    assert v.textos() == ("10:02:05.123", "10:04:10.623", "0:02:05,5")


def test_salida_sin_entrada_se_ignora():
    r = registro_ejemplo()
    assert [v.id for v in r.visitas] == [1, 2]      # el id 9 no aparece
    assert r.ignoradas == 1
    assert RegistroPersonas().agregar(5, "sale", t(10, 0)) is None


def test_quien_no_salio_queda_sin_salida():
    v = registro_ejemplo().visitas[1]
    assert v.salida is None and v.demora is None
    assert v.textos() == ("10:03:00.000", "sin salida", "")


def test_entrar_dos_veces_seguidas_deja_la_primera_hora():
    r = RegistroPersonas()
    r.agregar(1, "entra", t(10, 0))
    assert r.agregar(1, "entra", t(10, 1)) is None
    assert len(r.visitas) == 1 and r.visitas[0].entrada == t(10, 0)


def test_volver_a_entrar_despues_de_salir_es_otra_fila():
    r = RegistroPersonas()
    r.agregar(1, "entra", t(10, 0))
    r.agregar(1, "sale", t(10, 1))
    r.agregar(1, "entra", t(10, 2))
    assert len(r.visitas) == 2 and r.visitas[1].salida is None


def test_dorsal_une_entrada_y_salida_aunque_cambie_el_id():
    r = RegistroPersonas()
    r.agregar(1, "entra", t(10, 0), dorsal="123")
    r.agregar(7, "sale", t(10, 3), dorsal="123")    # el seguidor le cambio el id
    assert r.visitas[0].salida == t(10, 3) and r.ignoradas == 0


def test_dorsal_vacio_por_defecto():
    assert registro_ejemplo().visitas[0].dorsal == ""


def test_resumen():
    r = registro_ejemplo().resumen()
    assert (r.entraron, r.salieron, r.sin_salida) == (2, 1, 1)


def test_resumen_vacio():
    r = RegistroPersonas()
    assert (r.resumen().entraron, r.resumen().salieron) == (0, 0)
    assert "(nadie entro)" in r.texto_resumen()


def test_ultimas_mas_reciente_primero():
    # id 1 salio a las 10:04 (lo ultimo que paso), id 2 entro a las 10:03
    assert [v.id for v in registro_ejemplo().ultimas(2)] == [1, 2]


def test_texto_resumen():
    texto = registro_ejemplo().texto_resumen()
    assert "Entraron: 2" in texto and "Salieron: 1" in texto and "Sin salida: 1" in texto
    assert "id 1  entra 10:02:05.123  sale 10:04:10.623  0:02:05,5" in texto
    assert "id 2  entra 10:03:00.000  sin salida" in texto


def test_exportar_csv_para_excel_en_espanol(tmp_path):
    ruta = registro_ejemplo().exportar_csv(tmp_path / "sub" / "personas.csv")
    crudo = ruta.read_bytes()
    assert crudo.startswith(b"\xef\xbb\xbf")  # BOM de utf-8-sig
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        filas = list(csv.reader(f, delimiter=";"))
    assert filas[0] == ["n", "id", "dorsal", "fecha", "hora_entrada", "hora_salida", "demora_s"]
    assert filas[1] == ["1", "1", "", "2026-12-07", "10:02:05,123", "10:04:10,623", "125,500"]
    assert filas[2] == ["2", "2", "", "2026-12-07", "10:03:00,000", "", ""]
    assert len(filas) == 3


def test_lista_de_cruces_incluye_los_ignorados(tmp_path):
    r = registro_ejemplo()
    assert [(c.id, c.sentido) for c in r.cruces] == [(1, "entra"), (2, "entra"), (1, "sale"), (9, "sale")]
    lineas = r.exportar_cruces_csv(tmp_path / "c.csv").read_text(encoding="utf-8-sig").splitlines()
    assert lineas[0] == "n;fecha;hora;id;sentido;dorsal"
    assert lineas[1] == "1;2026-12-07;10:02:05,123;1;entra;"
    assert lineas[4] == "4;2026-12-07;10:05:00,000;9;sale;"
