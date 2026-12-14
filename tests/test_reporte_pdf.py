"""Pruebas del reporte PDF con entradas y salidas sinteticas."""
from datetime import datetime, timedelta

import pytest

from registro import RegistroPersonas
from reporte_pdf import DatosSesion, duracion_texto, generar_pdf, nombre_archivo

INICIO = datetime(2026, 12, 7, 10, 0, 0)


def sesion():
    return DatosSesion(INICIO, INICIO.replace(hour=11, minute=5, second=9), "webcam 0")


def registro_con(n):
    """n personas entran; las pares salen 90,5 s despues."""
    r = RegistroPersonas(("entra", "sale"))
    for i in range(n):
        entra = INICIO + timedelta(seconds=10 * i, milliseconds=i)
        r.agregar(i + 1, "entra", entra, str(100 + i))
        if i % 2 == 0:
            r.agregar(i + 1, "sale", entra + timedelta(seconds=90, milliseconds=500), str(100 + i))
    r.agregar(999, "sale", INICIO, "999")   # salida sin entrada: no debe aparecer
    r.agregar(998, "entra", INICIO)         # sin dorsal: solo se cuenta
    return r


def texto_pdf(ruta):
    pypdf = pytest.importorskip("pypdf")
    return "\n".join(p.extract_text() for p in pypdf.PdfReader(str(ruta)).pages)


def test_nombre_y_duracion():
    assert nombre_archivo(INICIO) == "reporte_2026-12-07_10-00-00.pdf"
    assert duracion_texto(INICIO, INICIO.replace(hour=11, minute=5, second=9)) == "1 h 5 min 9 s"


def test_pdf_con_personas(tmp_path):
    ruta = generar_pdf(registro_con(12), sesion(), tmp_path / "r" / "reporte.pdf")
    assert ruta.read_bytes().startswith(b"%PDF")
    texto = texto_pdf(ruta)
    for esperado in ["Reporte de entradas y salidas", "Datos de la sesión", "webcam 0",
                     "Entradas y salidas por dorsal", "Cruces sin dorsal leído (no registrados): entra 1, sale 0", "Entraron: 12", "Salieron: 6", "Sin salida: 6",
                     "Entrada", "Salida", "Demora", "Dorsal", "0:01:30,5", "sin salida", "Página 1"]:
        assert esperado in texto, esperado
    assert "999" not in texto
    # lo que se quito: sentidos, nombre de la linea e intervalos
    for quitado in ["Sentido", "Línea", "intervalo", "TOTAL"]:
        assert quitado not in texto, quitado


def test_pdf_sin_personas(tmp_path):
    ruta = generar_pdf(RegistroPersonas(), sesion(), tmp_path / "vacio.pdf")
    assert "Ningún dorsal entró en esta sesión" in texto_pdf(ruta)


def test_pdf_largo_varias_paginas(tmp_path):
    pypdf = pytest.importorskip("pypdf")
    ruta = generar_pdf(registro_con(300), sesion(), tmp_path / "largo.pdf")
    assert len(pypdf.PdfReader(str(ruta)).pages) > 1
