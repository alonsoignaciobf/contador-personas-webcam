"""Pruebas de la linea virtual con trayectorias sinteticas (sin camara)."""
import pytest

from linea import LineaVirtual, linea_desde_relativa, normal_sentido_1, parsear_linea


def linea_vertical():
    # vertical en x=100, de arriba (y=0) a abajo (y=200)
    return LineaVirtual((100, 0), (100, 200), "entrada", ("entra", "sale"))


def recorrer(linea, id_, puntos):
    cruces = [linea.actualizar(id_, p) for p in puntos]
    return [c for c in cruces if c]


def test_izquierda_a_derecha_es_sentido_1():
    cruces = recorrer(linea_vertical(), 1, [(80, 100), (95, 100), (105, 100), (120, 100)])
    assert len(cruces) == 1
    assert (cruces[0].id, cruces[0].linea, cruces[0].direccion) == (1, "entrada", "entra")


def test_derecha_a_izquierda_es_sentido_2():
    cruces = recorrer(linea_vertical(), 2, [(130, 50), (110, 50), (90, 50)])
    assert [c.direccion for c in cruces] == ["sale"]


def test_sin_cruce_no_cuenta():
    linea = linea_vertical()
    assert recorrer(linea, 3, [(10, 10), (50, 50), (90, 190)]) == []
    assert linea.total == 0


def test_cada_id_se_cuenta_una_sola_vez():
    linea = linea_vertical()
    ida_y_vuelta = [(90, 100), (110, 100), (90, 100), (110, 100)]
    assert len(recorrer(linea, 4, ida_y_vuelta)) == 1
    assert linea.total == 1


def test_varios_ids_independientes():
    linea = linea_vertical()
    recorrer(linea, 1, [(90, 10), (110, 10)])
    recorrer(linea, 2, [(110, 20), (90, 20)])
    recorrer(linea, 3, [(90, 30), (95, 30)])  # no alcanza a cruzar
    assert linea.total == 2


def test_quedarse_sobre_la_linea_y_luego_pasar():
    cruces = recorrer(linea_vertical(), 5, [(90, 100), (100, 100), (100, 101), (110, 100)])
    assert [c.direccion for c in cruces] == ["entra"]


def test_volver_sin_pasar_no_cuenta():
    linea = linea_vertical()
    assert recorrer(linea, 6, [(90, 100), (100, 100), (90, 100)]) == []


def test_cruce_fuera_del_segmento_no_cuenta():
    # la linea solo mide 200 px de alto; pasar por y=300 no la corta
    assert recorrer(linea_vertical(), 7, [(90, 300), (110, 300)]) == []


def test_cruce_cuando_el_id_desaparece_unos_cuadros():
    # el seguidor pierde a la persona y la recupera al otro lado con el mismo id
    linea = linea_vertical()
    assert recorrer(linea, 8, [(60, 100)]) == []
    assert [c.direccion for c in recorrer(linea, 8, [(140, 100)])] == ["entra"]


def test_linea_horizontal_flecha_hacia_abajo():
    # horizontal de derecha a izquierda: el sentido 1 debe ser bajar
    linea = LineaVirtual((200, 100), (0, 100))
    nx, ny = normal_sentido_1(linea.p1, linea.p2)
    assert ny > 0 and abs(nx) < 1e-9
    assert [c.direccion for c in recorrer(linea, 1, [(50, 90), (50, 110)])] == ["entra"]


def test_flecha_apunta_al_sentido_1_en_vertical():
    nx, ny = normal_sentido_1((100, 0), (100, 200))
    assert nx > 0 and abs(ny) < 1e-9


def test_linea_desde_relativa():
    linea = linea_desde_relativa((0.5, 0, 0.5, 1), 640, 480)
    assert linea.p1 == (320, 0) and linea.p2 == (320, 480)


@pytest.mark.parametrize("texto", ["0.5,0,0.5", "0.5,0,0.5,1.2", "a,b,c,d", "0.3,0.3,0.3,0.3"])
def test_parsear_linea_invalida(texto):
    with pytest.raises(ValueError):
        parsear_linea(texto)


def test_parsear_linea_valida():
    assert parsear_linea("0,0.6,1,0.6") == (0.0, 0.6, 1.0, 0.6)
