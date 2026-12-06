"""Pruebas del reporte PDF con eventos sinteticos."""
from datetime import datetime

import pytest

from registro import RegistroEventos
from reporte_pdf import DatosSesion, duracion_texto, generar_pdf, nombre_archivo

INICIO = datetime(2026, 12, 7, 10, 0, 0)


def sesion():
    return DatosSesion(INICIO, INICIO.replace(hour=11, minute=5, second=9), "webcam 0", "entrada",
                       ("entra", "sale"), "yolov8n.pt", 0.4)


def registro_con(n):
    r = RegistroEventos(("entra", "sale"))
    for i in range(n):
        r.agregar(i + 1, "entrada", "entra" if i % 3 else "sale",
                  INICIO.replace(minute=(i * 7) % 60, second=i % 60, microsecond=i * 1000))
    return r


def texto_pdf(ruta):
    pypdf = pytest.importorskip("pypdf")
    return "\n".join(p.extract_text() for p in pypdf.PdfReader(str(ruta)).pages)


def test_nombre_y_duracion():
    assert nombre_archivo(INICIO) == "reporte_2026-12-07_10-00-00.pdf"
    assert duracion_texto(INICIO, INICIO.replace(hour=11, minute=5, second=9)) == "1 h 5 min 9 s"


def test_pdf_con_cruces(tmp_path):
    ruta = generar_pdf(registro_con(12), sesion(), tmp_path / "r" / "reporte.pdf", 15)
    assert ruta.read_bytes().startswith(b"%PDF")
    texto = texto_pdf(ruta)
    for esperado in ["Reporte de conteo de personas", "TOTAL", "12", "webcam 0", "Detalle de cruces",
                     "Cruces por intervalo de 15 minutos", "Datos de la sesión", "Página 1"]:
        assert esperado in texto


def test_pdf_sin_cruces(tmp_path):
    ruta = generar_pdf(RegistroEventos(("entra", "sale")), sesion(), tmp_path / "vacio.pdf")
    assert "No se registraron cruces" in texto_pdf(ruta)


def test_pdf_largo_varias_paginas(tmp_path):
    pypdf = pytest.importorskip("pypdf")
    ruta = generar_pdf(registro_con(300), sesion(), tmp_path / "largo.pdf", 5)
    assert len(pypdf.PdfReader(str(ruta)).pages) > 1
