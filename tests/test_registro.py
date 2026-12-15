"""Pruebas del registro por dorsal (entrada, salida, demora) con horas sinteticas."""
import csv
from datetime import datetime, timedelta

from registro import RegistroPersonas, demora_texto, hora_ms

BASE = datetime(2026, 12, 7, 10, 0, 0)


def t(h, m, s=0, ms=0):
    return BASE.replace(hour=h, minute=m, second=s, microsecond=ms * 1000)


def registro_ejemplo():
    r = RegistroPersonas(("entra", "sale"))
    r.agregar(1, "entra", t(10, 2, 5, 123), "7")
    r.agregar(2, "entra", t(10, 3, 0, 0), "12")
    r.agregar(1, "sale", t(10, 4, 10, 623), "7")     # el 7 se demora 2 min 5,5 s
    r.agregar(9, "sale", t(10, 5, 0, 0), "25")       # sale sin haber entrado: se ignora
    r.agregar(4, "entra", t(10, 6, 0, 0))            # sin dorsal: no tiene fila
    return r


def test_hora_con_milisegundos():
    assert hora_ms(t(9, 5, 7, 42)) == "09:05:07.042"


def test_demora_texto():
    assert demora_texto(timedelta(minutes=2, seconds=5, milliseconds=500)) == "0:02:05,5"
    assert demora_texto(timedelta(hours=1, seconds=3, milliseconds=99)) == "1:00:03,0"
    assert demora_texto(timedelta(seconds=4.2)) == "0:00:04,2"      # sin error de redondeo


def test_una_fila_por_dorsal_con_entrada_salida_y_demora():
    r = registro_ejemplo()
    assert [v.dorsal for v in r.visitas] == ["7", "12"]
    v = r.visitas[0]
    assert (v.entrada, v.salida) == (t(10, 2, 5, 123), t(10, 4, 10, 623))
    assert v.textos() == ("10:02:05.123", "10:04:10.623", "0:02:05,5")
    assert r.visitas[1].textos() == ("10:03:00.000", "sin salida", "")


def test_salida_sin_entrada_se_ignora_y_sin_dorsal_no_tiene_fila():
    r = registro_ejemplo()
    assert r.ignoradas == 1
    assert (r.resumen().sin_dorsal_entra, r.resumen().sin_dorsal_sale) == (1, 0)
    assert len(r.cruces) == 5                        # igual quedan todos en la lista de cruces


def test_mismo_dorsal_con_otro_id_es_la_misma_fila():
    r = RegistroPersonas()
    r.agregar(1, "entra", t(10, 0), "7")
    r.agregar(5, "sale", t(10, 3), "7")              # volvio a la imagen con otro id
    assert len(r.visitas) == 1 and r.visitas[0].salida == t(10, 3)


def test_primera_entrada_y_ultima_salida():
    r = RegistroPersonas()
    r.agregar(1, "entra", t(10, 0), "7")
    r.agregar(1, "sale", t(10, 1), "7")
    r.agregar(1, "entra", t(10, 2), "7")             # vuelve a entrar: sigue siendo la misma fila
    r.agregar(1, "sale", t(10, 5), "7")
    (v,) = r.visitas
    assert (v.entrada, v.salida) == (t(10, 0), t(10, 5))


def test_resumen_y_texto():
    r = registro_ejemplo()
    res = r.resumen()
    assert (res.entraron, res.salieron, res.sin_salida) == (2, 1, 1)
    texto = r.texto_resumen()
    assert "1. dorsal 7  entra 10:02:05.123  sale 10:04:10.623  0:02:05,5" in texto
    assert "2. dorsal 12  entra 10:03:00.000  sin salida" in texto
    assert "Cruces sin dorsal leido (no registrados): entra 1, sale 0" in texto
    assert " id" not in texto


def test_resumen_vacio():
    r = RegistroPersonas()
    assert (r.resumen().entraron, r.resumen().salieron) == (0, 0)
    assert "(ningun dorsal entro)" in r.texto_resumen()


def test_ultimas_mas_reciente_primero():
    # el 7 salio a las 10:04 (lo ultimo que paso con fila), el 12 entro a las 10:03
    assert [v.dorsal for v in registro_ejemplo().ultimas(2)] == ["7", "12"]


def test_exportar_csv_para_excel_en_espanol(tmp_path):
    ruta = registro_ejemplo().exportar_csv(tmp_path / "sub" / "personas.csv")
    assert ruta.read_bytes().startswith(b"\xef\xbb\xbf")  # BOM de utf-8-sig
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        filas = list(csv.reader(f, delimiter=";"))
    assert filas[0] == ["n", "dorsal", "fecha", "hora_entrada", "hora_salida", "demora_s",
                        "metodo_entrada", "metodo_salida"]
    assert filas[1] == ["1", "7", "2026-12-07", "10:02:05,123", "10:04:10,623", "125,500", "", ""]
    assert filas[2] == ["2", "12", "2026-12-07", "10:03:00,000", "", "", "", ""]
    assert len(filas) == 3


def test_lista_de_cruces_sin_id(tmp_path):
    lineas = registro_ejemplo().exportar_cruces_csv(tmp_path / "c.csv").read_text(encoding="utf-8-sig").splitlines()
    assert lineas[0] == "n;fecha;hora;sentido;dorsal;metodo"
    assert lineas[1] == "1;2026-12-07;10:02:05,123;entra;7;"
    assert lineas[5] == "5;2026-12-07;10:06:00,000;entra;;"


def test_reconstruir_cuando_se_lee_el_marcador_despues():
    # entra con id 1 (dorsal 7 leido). Sale de la imagen, vuelve como id 5 y cruza de salida
    # ANTES de que se le vuelva a leer el marcador: ese cruce queda sin dorsal.
    r = RegistroPersonas()
    r.agregar(1, "entra", t(10, 0), "7")
    r.agregar(5, "sale", t(10, 3))
    assert r.visitas[0].salida is None and r.resumen().sin_dorsal_sale == 1
    final = r.reconstruir({1: "7", 5: "7"}.get)      # despues se leyo el 7 en el id 5
    (v,) = final.visitas
    assert (v.dorsal, v.salida, final.resumen().sin_dorsal_sale) == ("7", t(10, 3), 0)


def test_hora_estimada_lleva_asterisco_y_metodo(tmp_path):
    from registro import CruceRegistrado
    r = RegistroPersonas.desde_cruces([CruceRegistrado(t(10, 0), 1, "entra", "7"),
                                       CruceRegistrado(t(10, 2), -1, "sale", "7", "marcador")])
    (v,) = r.visitas
    assert v.textos() == ("10:00:00.000", "10:02:00.000*", "0:02:00,0") and r.estimadas == 1
    assert "* hora estimada con el marcador" in r.texto_resumen()
    filas = r.exportar_csv(tmp_path / "p.csv").read_text(encoding="utf-8-sig").splitlines()
    assert filas[1].endswith(";;marcador")
