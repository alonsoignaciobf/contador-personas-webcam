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


def test_entrar_y_salir_cuenta_los_dos_cruces():
    # caso real: una persona entra y despues sale sin dejar de verse -> 2 cruces
    linea = linea_vertical()
    cruces = recorrer(linea, 4, [(60, 100), (140, 100), (150, 100), (60, 100)])
    assert [c.direccion for c in cruces] == ["entra", "sale"]
    assert linea.total == 2


def test_temblor_sobre_la_linea_no_suma_con_margen():
    # parado sobre la linea, el centro de la caja tiembla unos pixeles a cada lado
    linea = LineaVirtual((100, 0), (100, 200), margen=15)
    temblor = [(80, 100), (95, 100), (106, 100), (93, 100), (108, 100), (97, 100), (104, 100), (125, 100)]
    assert [c.direccion for c in recorrer(linea, 9, temblor)] == ["entra"]


def test_sin_margen_el_temblor_si_sumaria():
    # muestra para que sirve el margen: sin el, el mismo temblor cuenta varias veces
    assert len(recorrer(linea_vertical(), 9, [(80, 100), (95, 100), (106, 100), (93, 100), (108, 100)])) == 3


def test_id_nuevo_que_aparece_sobre_la_linea_no_cuenta_al_salir_de_ella():
    # si el seguidor da un id nuevo justo en la linea, no se sabe de que lado venia
    linea = LineaVirtual((100, 0), (100, 200), margen=15)
    assert recorrer(linea, 10, [(105, 100), (92, 100), (130, 100)]) == []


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
    assert linea.margen == 0.05 * 480


@pytest.mark.parametrize("texto", ["0.5,0,0.5", "0.5,0,0.5,1.2", "a,b,c,d", "0.3,0.3,0.3,0.3"])
def test_parsear_linea_invalida(texto):
    with pytest.raises(ValueError):
        parsear_linea(texto)


def test_parsear_linea_valida():
    assert parsear_linea("0,0.6,1,0.6") == (0.0, 0.6, 1.0, 0.6)
