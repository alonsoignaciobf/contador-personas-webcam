"""Pruebas de la lectura de marcadores y la votacion de dorsales (imagenes sinteticas, sin YOLO)."""

from types import SimpleNamespace

import numpy as np
import pytest

from dorsales import (VotacionDorsales, cargar_inscritos, crear_detector, imagen_marcador,
                      leer_marcadores, marcadores_por_persona)


def persona(x1, y1, x2, y2, id_=1):
    return SimpleNamespace(id=id_, x1=x1, y1=y1, x2=x2, y2=y2, centro=((x1 + x2) / 2, (y1 + y2) / 2))


def cuadro_con(marcadores, ancho=640, alto=480):
    """Fondo gris con marcadores pegados: [(numero, x, y, lado)] con (x, y) = esquina superior izquierda."""
    f = np.full((alto, ancho, 3), 150, np.uint8)
    for numero, x, y, lado in marcadores:
        m = imagen_marcador(numero, lado)
        h, w = m.shape
        f[y:y + h, x:x + w] = m[:, :, None]
    return f


def test_lee_un_marcador_en_toda_la_imagen():
    f = cuadro_con([(7, 100, 100, 60)])
    lecturas = leer_marcadores(crear_detector(), f)
    assert [n for n, _ in lecturas] == [7]
    cx, cy = lecturas[0][1]
    assert abs(cx - (100 + 45)) < 3 and abs(cy - (100 + 45)) < 3   # 60 + borde blanco de 15 por lado


def test_cada_marcador_queda_con_la_persona_que_lo_lleva():
    f = cuadro_con([(7, 110, 150, 40), (12, 410, 150, 40)])
    personas = [persona(80, 80, 200, 400, 1), persona(380, 80, 500, 400, 2)]
    assert marcadores_por_persona(crear_detector(), f, personas) == [(7,), (12,)]


def test_marcador_fuera_de_las_cajas_no_se_asigna():
    f = cuadro_con([(7, 500, 50, 40)])
    assert marcadores_por_persona(crear_detector(), f, [persona(80, 80, 200, 400)]) == [()]


def test_en_cajas_superpuestas_el_marcador_va_a_la_persona_mas_cercana():
    # dos corredores apretados: las cajas se cruzan y el marcador 12 cae en ambas
    f = cuadro_con([(7, 100, 160, 30), (12, 190, 160, 30)])
    personas = [persona(80, 80, 220, 400, 1), persona(160, 80, 300, 400, 2)]
    assert marcadores_por_persona(crear_detector(), f, personas) == [(7,), (12,)]


def test_marcador_chico_se_lee_agrandando_el_recorte():
    f = cuadro_con([(25, 130, 200, 16)])     # 16 px de lado: muy chico
    assert marcadores_por_persona(crear_detector(), f, [persona(110, 100, 180, 320)]) == [(25,)]


def test_votacion_elige_el_mas_votado():
    v = VotacionDorsales()
    for _ in range(4):
        v.agregar(1, (7,))
    v.agregar(1, (1,))                         # una lectura equivocada
    r = v.voto(1)
    assert r.dorsal == "7" and r.votos == 4 and r.total == 5 and r.dudoso


def test_sin_lecturas_no_hay_dorsal():
    assert VotacionDorsales().dorsal(99) == ""


def test_empate_queda_sin_dorsal_y_dudoso():
    v = VotacionDorsales()
    v.agregar(1, (7,))
    v.agregar(1, (12,))
    r = v.voto(1)
    assert r.dorsal == "" and r.dudoso


def test_min_votos():
    v = VotacionDorsales(min_votos=2)
    v.agregar(1, (7,))
    assert v.dorsal(1) == ""
    v.agregar(1, (7,))
    assert v.dorsal(1) == "7"


def test_tabla_de_inscritos(tmp_path):
    ruta = tmp_path / "inscritos.csv"
    ruta.write_text("marcador;dorsal;categoria\n7;1007;6K\n12;2012;3K\n", encoding="utf-8-sig")
    v = VotacionDorsales(inscritos=cargar_inscritos(ruta))
    v.agregar(1, (7,))
    v.agregar(2, (99,))
    assert v.dorsal(1) == "1007"
    assert v.dorsal(2) == "?99"               # marcador que no esta en la tabla: se marca para revisar


def test_tabla_con_marcador_repetido_da_error(tmp_path):
    ruta = tmp_path / "inscritos.csv"
    ruta.write_text("marcador;dorsal\n7;1\n7;2\n", encoding="utf-8-sig")
    with pytest.raises(ValueError, match="repetido"):
        cargar_inscritos(ruta)


def test_diccionario_desconocido():
    with pytest.raises(ValueError):
        crear_detector("DICT_NO_EXISTE")


def test_pdf_de_marcadores(tmp_path):
    from pypdf import PdfReader
    from generar_marcadores import generar_pdf
    ruta = generar_pdf(tmp_path / "m.pdf", [7, 7, 8], 10, 2, "DICT_4X4_250")
    paginas = PdfReader(ruta).pages
    assert len(paginas) == 2
    assert "7" in paginas[0].extract_text() and "8" in paginas[1].extract_text()


def test_completar_dorsales_al_cerrar_y_lista_de_revision():
    from contador_personas import completar_dorsales
    from registro import RegistroPersonas
    reg = RegistroPersonas(("entra", "sale"))
    reg.agregar(1, "entra", dorsal="3")       # provisorio: al cruzar solo se habia leido el 3
    reg.agregar(2, "entra")                   # nunca se leyo su marcador
    v = VotacionDorsales()
    v.agregar(1, (3,))
    for _ in range(3):
        v.agregar(1, (7,))                    # despues de cruzar se leyo bien varias veces
    cambios, revisar = completar_dorsales(reg, v)
    assert cambios == 1 and reg.visitas[0].dorsal == "7"
    assert len(revisar) == 2 and "7 x3, 3 x1" in revisar[0] and "sin lecturas" in revisar[1]
