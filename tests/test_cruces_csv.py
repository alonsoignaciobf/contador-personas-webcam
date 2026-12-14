"""Pruebas de la lectura de CSV de cruces (horas con coma o punto, filas vacias, errores)."""
import pytest

from cruces_csv import hora_texto, leer_cruces, parsear_hora, tiempo_texto


def escribir(ruta, texto):
    ruta.write_text(texto, encoding="utf-8-sig")
    return ruta


def test_parsear_hora():
    assert parsear_hora("10:02:05,123") == pytest.approx(36125.123)
    assert parsear_hora("10:02:05.5") == pytest.approx(36125.5)
    assert parsear_hora("10:02") == 36120
    for malo in ("25:00:00", "10:61:00", "abc", "10"):
        with pytest.raises(ValueError):
            parsear_hora(malo)


def test_textos():
    assert hora_texto(36125.123) == "10:02:05,123"
    assert tiempo_texto(1265.34) == "0:21:05,3"
    assert tiempo_texto(3600.04) == "1:00:00,0"
    assert tiempo_texto(-2.5) == "-0:00:02,5"


def test_leer_cruces_del_contador(tmp_path):
    ruta = escribir(tmp_path / "c.csv", "n;fecha;hora;id;sentido;dorsal\n"
                                        "1;2026-12-15;10:00:01,250;3;entra;7\n\n"
                                        "2;2026-12-15;10:00:09,000;4;SALE;\n")
    filas = leer_cruces(ruta)
    assert [(f.hora, f.sentido, f.id, f.dorsal) for f in filas] == [(36001.25, "entra", "3", "7"),
                                                                   (36009.0, "sale", "4", "")]
    assert filas[1].linea == 4          # numero de fila del archivo (la vacia cuenta)


def test_hora_vacia(tmp_path):
    ruta = escribir(tmp_path / "c.csv", "hora;sentido;dorsal\n;entra;12\n")
    with pytest.raises(ValueError, match="no tiene hora"):
        leer_cruces(ruta)
    assert leer_cruces(ruta, hora_obligatoria=False)[0].hora is None


def test_faltan_columnas(tmp_path):
    ruta = escribir(tmp_path / "c.csv", "hora,sentido\n10:00:00,entra\n")     # separador equivocado
    with pytest.raises(ValueError, match="faltan las columnas"):
        leer_cruces(ruta)
