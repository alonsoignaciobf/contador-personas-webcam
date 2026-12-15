"""Pruebas de la hora de cruce por marcador (grupos) con avistamientos sinteticos."""
from datetime import datetime, timedelta

import pytest

from cruces_marcador import EXTRAPOLADO, MARCADOR, ORDEN, CruceEstimado, TrayectoriasMarcador, combinar
from linea import linea_desde_relativa
from registro import CruceRegistrado

T0 = datetime(2026, 12, 15, 10, 0, 0)


def s(seg):
    return T0 + timedelta(seconds=seg)


def tray():
    linea = linea_desde_relativa((0.5, 0, 0.5, 1), 640, 480)       # vertical en x=320, margen 24 px
    return TrayectoriasMarcador(linea, 640)


def test_cruce_interpolado_entre_avistamientos_a_cada_lado():
    t = tray()
    for seg, x in [(0, 200), (1, 260), (3, 380), (4, 440)]:          # no se vio justo al cruzar
        t.agregar("7", (x, 240), s(seg))
    (c,) = t.estimaciones()
    assert (c.dorsal, c.sentido, c.metodo) == ("7", "entra", MARCADOR)
    assert c.hora == s(2)                                            # x=320 a mitad de camino


def test_sentido_contrario_y_temblor_en_la_franja_no_cuenta():
    t = tray()
    for seg, x in [(0, 500), (1, 330), (2, 310), (3, 325), (4, 100)]:  # 330/310/325 en la franja
        t.agregar("9", (x, 240), s(seg))
    (c,) = t.estimaciones()
    assert c.sentido == "sale"


def test_extrapola_si_se_acercaba_y_desaparecio():
    t = tray()
    t.agregar("12", (200, 240), s(0))
    t.agregar("12", (260, 240), s(1))                                # 60 px/s, le faltan 60 px
    (c,) = t.estimaciones()
    assert (c.metodo, c.sentido, c.hora) == (EXTRAPOLADO, "entra", s(2))


def test_en_vivo_no_extrapola_a_quien_se_acaba_de_ver():
    t = tray()
    t.agregar("12", (200, 240), s(0))
    t.agregar("12", (260, 240), s(1))
    assert t.estimaciones(ahora=s(2)) == []                          # la camara aun puede verlo cruzar
    (c,) = t.estimaciones(ahora=s(3))                                # 2 s sin verse: ahora si
    assert c.metodo == EXTRAPOLADO


def test_no_extrapola_si_se_alejaba_o_estaba_lejos():
    t = tray()
    t.agregar("1", (260, 240), s(0))
    t.agregar("1", (200, 240), s(1))                                 # se aleja
    t.agregar("2", (10, 240), s(0))
    t.agregar("2", (20, 240), s(1))                                  # lejos y lento
    assert t.estimaciones() == []


def test_combinar_no_duplica_y_asigna_cruces_sin_dorsal():
    cruces = [CruceRegistrado(s(2.1), 1, "entra", "7"),              # el 7 ya tiene cruce de camara
              CruceRegistrado(s(5.0), 2, "entra", ""),               # cruce sin dorsal
              CruceRegistrado(s(20.0), 3, "entra", "")]              # otro, lejos en el tiempo
    estimados = [CruceEstimado("7", "entra", s(2.0), MARCADOR),
                 CruceEstimado("12", "entra", s(5.5), MARCADOR),
                 CruceEstimado("25", "entra", s(9.0), EXTRAPOLADO)]
    final = combinar(cruces, estimados)
    assert [(c.dorsal, c.metodo, c.hora) for c in final] == [
        ("7", "", s(2.1)), ("12", ORDEN, s(5.0)), ("25", EXTRAPOLADO, s(9.0)), ("", "", s(20.0))]
    assert cruces[1].dorsal == ""                                    # no modifica la lista original


@pytest.mark.parametrize("dorsal", ["", "7"])
def test_avistamiento_sin_dorsal_se_ignora(dorsal):
    t = tray()
    t.agregar(dorsal, (100, 240), s(0))
    assert bool(t.avistamientos) == bool(dorsal)
