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
    assert "1. sin dorsal  entra 10:02:05.123  sale 10:04:10.623  0:02:05,5" in texto
    assert "2. sin dorsal  entra 10:03:00.000  sin salida" in texto
    assert "id" not in texto.replace("Salieron", "").replace("salida", "")


def test_exportar_csv_para_excel_en_espanol(tmp_path):
    ruta = registro_ejemplo().exportar_csv(tmp_path / "sub" / "personas.csv")
    crudo = ruta.read_bytes()
    assert crudo.startswith(b"\xef\xbb\xbf")  # BOM de utf-8-sig
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        filas = list(csv.reader(f, delimiter=";"))
    assert filas[0] == ["n", "dorsal", "fecha", "hora_entrada", "hora_salida", "demora_s"]
    assert filas[1] == ["1", "", "2026-12-07", "10:02:05,123", "10:04:10,623", "125,500"]
    assert filas[2] == ["2", "", "2026-12-07", "10:03:00,000", "", ""]
    assert len(filas) == 3


def test_lista_de_cruces_incluye_los_ignorados(tmp_path):
    r = registro_ejemplo()
    assert [(c.id, c.sentido) for c in r.cruces] == [(1, "entra"), (2, "entra"), (1, "sale"), (9, "sale")]
    lineas = r.exportar_cruces_csv(tmp_path / "c.csv").read_text(encoding="utf-8-sig").splitlines()
    assert lineas[0] == "n;fecha;hora;sentido;dorsal"
    assert lineas[1] == "1;2026-12-07;10:02:05,123;entra;"
    assert lineas[4] == "4;2026-12-07;10:05:00,000;sale;"


def test_dorsal_primero_en_el_texto():
    r = RegistroPersonas()
    r.agregar(1, "entra", t(10, 0), dorsal="7")
    r.agregar(4, "sale", t(10, 2), dorsal="7")
    assert "1. dorsal 7  entra 10:00:00.000  sale 10:02:00.000  0:02:00,0" in r.texto_resumen()


def test_reconstruir_une_salida_que_en_vivo_se_ignoro():
    # entra con id 1 (dorsal 7 leido). Sale de la imagen, vuelve como id 5 y cruza de salida
    # ANTES de que se le vuelva a leer el marcador: en vivo la salida se ignora.
    r = RegistroPersonas()
    r.agregar(1, "entra", t(10, 0), dorsal="7")
    r.agregar(5, "sale", t(10, 3))
    assert r.visitas[0].salida is None and r.ignoradas == 1
    # despues de cruzar se leyo el 7 en el id 5: al cerrar se rehace con el dorsal final
    final = r.reconstruir({1: "7", 5: "7"}.get)
    (v,) = final.visitas
    assert (v.dorsal, v.ids, v.salida, final.ignoradas) == ("7", [1, 5], t(10, 3), 0)


def test_reconstruir_une_dos_ids_del_mismo_dorsal_y_no_mezcla_otros():
    r = RegistroPersonas()
    r.agregar(1, "entra", t(10, 0))                 # dorsal provisorio vacio
    r.agregar(2, "entra", t(10, 1), dorsal="12")
    r.agregar(3, "sale", t(10, 5))
    r.agregar(1, "sale", t(10, 6))
    final = r.reconstruir({1: "7", 3: "7", 2: "12"}.get)
    assert [(v.dorsal, v.ids, v.salida) for v in final.visitas] == [("7", [1, 3], t(10, 5)), ("12", [2], None)]
    assert final.ignoradas == 1                     # la 2a salida del 7 (ya habia salido)


def test_id_no_une_con_una_fila_de_otro_dorsal():
    r = RegistroPersonas()
    r.agregar(1, "entra", t(10, 0), dorsal="7")
    assert r.agregar(1, "sale", t(10, 1), dorsal="9") is None     # el id 1 ahora es otra persona
