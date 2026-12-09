"""Pruebas del reasociador de ids con detecciones sinteticas."""
import itertools

from e3_seguimiento import PersonaSeguida
from linea import LineaVirtual
from reasociar import ReasociadorIds


def persona(id_, cx, alto=200, cy=300):
    return PersonaSeguida(id_, int(cx - 30), int(cy - alto / 2), int(cx + 30), int(cy + alto / 2), 0.8)


def ids(salida):
    return [p.id for p in salida]


def test_ids_estables_empiezan_en_1():
    r = ReasociadorIds()
    assert ids(r.actualizar([persona(57, 100), persona(58, 400)])) == [1, 2]


def test_id_nuevo_cerca_de_uno_perdido_recupera_el_id():
    r = ReasociadorIds()
    (a,) = ids(r.actualizar([persona(5, 100)]))
    assert r.actualizar([]) == []                                  # el seguidor la pierde
    assert ids(r.actualizar([persona(9, 160)])) == [a]             # vuelve con id 9, a 60 px
    assert ids(r.actualizar([persona(9, 220)])) == [a]


def test_id_nuevo_lejos_no_se_mezcla():
    r = ReasociadorIds()
    (a,) = ids(r.actualizar([persona(5, 100)]))
    assert ids(r.actualizar([persona(9, 500)])) != [a]             # 400 px > 0.8 * 200


def test_no_roba_el_id_de_alguien_que_sigue_presente():
    r = ReasociadorIds()
    (a,) = ids(r.actualizar([persona(5, 100)]))
    salida = ids(r.actualizar([persona(5, 110), persona(9, 150)]))
    assert salida[0] == a and salida[1] != a


def test_perdido_demasiado_tiempo_no_se_recupera():
    r = ReasociadorIds(max_perdido=2)
    (a,) = ids(r.actualizar([persona(5, 100)]))
    for _ in range(3):
        r.actualizar([])
    assert ids(r.actualizar([persona(9, 120)])) != [a]


def test_elige_la_pareja_mas_cercana():
    r = ReasociadorIds()
    a, b = ids(r.actualizar([persona(1, 100), persona(2, 200)]))
    # dos detecciones nuevas: cada una debe quedar con su vecino mas cercano
    assert ids(r.actualizar([persona(8, 190), persona(7, 110)])) == [b, a]


def test_seguidor_simple_con_ids_temporales():
    # sin ByteTrack: cada deteccion trae un id temporal distinto
    temp = itertools.count(1000)
    r = ReasociadorIds()
    vistos = set()
    for cx in range(100, 600, 50):
        vistos.update(ids(r.actualizar([persona(next(temp), cx), persona(next(temp), cx, cy=900)])))
    assert len(vistos) == 2


def test_con_ids_que_cambian_la_linea_igual_cuenta_el_cruce():
    linea = LineaVirtual((300, 0), (300, 600))
    r = ReasociadorIds()
    cruces = []
    for i, cx in enumerate(range(150, 500, 60)):
        for p in r.actualizar([persona(100 + i, cx)]):
            c = linea.actualizar(p.id, p.centro)
            if c:
                cruces.append(c)
    assert [c.direccion for c in cruces] == ["entra"]


def test_sin_reasociar_ese_mismo_caso_no_cuenta():
    linea = LineaVirtual((300, 0), (300, 600))
    cruces = [linea.actualizar(100 + i, persona(100 + i, cx).centro) for i, cx in enumerate(range(150, 500, 60))]
    assert not any(cruces)


def test_quien_sale_por_el_borde_no_se_une_con_quien_entra():
    # A sale por la derecha y justo despues B entra por el mismo borde: son personas distintas
    r = ReasociadorIds()
    (a,) = ids(r.actualizar([persona(1, 615)], (640, 480)))   # caja hasta x=645: toca el borde
    r.actualizar([], (640, 480))
    assert ids(r.actualizar([persona(2, 610)], (640, 480))) != [a]


def test_sin_borde_si_se_une():
    r = ReasociadorIds()
    (a,) = ids(r.actualizar([persona(1, 300, cy=240, alto=200)], (640, 480)))
    r.actualizar([], (640, 480))
    assert ids(r.actualizar([persona(2, 330, cy=240, alto=200)], (640, 480))) == [a]


def test_usa_la_velocidad_cuando_dos_personas_se_cruzan():
    # A camina a la derecha 60 px por deteccion; B esta quieta cerca. En la deteccion
    # en que el seguidor cambia los ids, A debe seguir siendo A (por su velocidad).
    r = ReasociadorIds()
    a, b = ids(r.actualizar([persona(1, 100), persona(2, 210)]))
    assert ids(r.actualizar([persona(1, 160), persona(2, 210)])) == [a, b]
    # ids nuevos para ambos: A esta en 220 (predicho 220), B sigue en 210
    salida = r.actualizar([persona(8, 220), persona(9, 205)])
    assert ids(salida) == [a, b]


def persona_cortada(id_, cx, ancho_cuadro=640, alto_cuadro=480):
    """Persona cerca de la webcam: la caja llega hasta el borde inferior del cuadro."""
    return PersonaSeguida(id_, int(cx - 60), 30, int(cx + 60), alto_cuadro, 0.8)


def test_persona_cortada_abajo_mantiene_el_id_y_se_cuenta():
    # Caso real con la webcam del notebook: la caja toca el borde de abajo todo el rato.
    # Antes cada deteccion daba un id nuevo y la linea nunca contaba el cruce.
    temp = itertools.count(1000)
    r = ReasociadorIds()
    linea = LineaVirtual((320, 0), (320, 480))
    vistos, cruces = set(), []
    for cx in range(80, 600, 40):
        for p in r.actualizar([persona_cortada(next(temp), cx)], (640, 480)):
            vistos.add(p.id)
            c = linea.actualizar(p.id, p.centro)
            if c:
                cruces.append(c.direccion)
    assert len(vistos) == 1
    assert cruces == ["entra"]


def test_cortada_abajo_y_perdida_un_momento_se_recupera():
    r = ReasociadorIds()
    (a,) = ids(r.actualizar([persona_cortada(1, 200)], (640, 480)))
    assert ids(r.actualizar([persona_cortada(2, 240)], (640, 480))) == [a]   # va a la derecha
    r.actualizar([], (640, 480))                                             # no se detecta
    assert ids(r.actualizar([persona_cortada(3, 320)], (640, 480))) == [a]


def test_quien_sale_caminando_por_la_derecha_no_se_une_con_quien_entra():
    r = ReasociadorIds()
    (a,) = ids(r.actualizar([persona(1, 560)], (640, 480)))
    assert ids(r.actualizar([persona(1, 615)], (640, 480))) == [a]   # toca el borde derecho yendo hacia el
    r.actualizar([], (640, 480))                                     # salio
    assert ids(r.actualizar([persona(2, 610)], (640, 480))) != [a]   # otra persona entra por ahi
