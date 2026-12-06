"""Pruebas del detector en hilo con una funcion falsa (sin modelo ni camara)."""
import time
from datetime import datetime

import pytest

from hilo_deteccion import DetectorEnHilo


def test_procesa_y_conserva_la_hora_del_cuadro():
    d = DetectorEnHilo(lambda f: f * 2)
    hora = datetime(2026, 12, 7, 10, 0, 0, 123000)
    d.enviar(21, hora)
    d.esperar_libre()
    assert d.tomar_resultado() == (42, hora)
    assert d.tomar_resultado() is None   # el resultado se entrega una sola vez
    d.detener()


def test_modo_video_procesa_todos_los_cuadros():
    vistos = []
    d = DetectorEnHilo(lambda f: vistos.append(f) or f)
    for i in range(20):
        d.enviar(i, datetime.now())
        d.esperar_libre()
    d.detener()
    assert vistos == list(range(20))


def test_modo_camara_descarta_cuadros_viejos():
    vistos = []

    def lenta(f):
        time.sleep(0.05)
        vistos.append(f)
        return f

    d = DetectorEnHilo(lenta)
    for i in range(20):          # llegan mas rapido de lo que se procesan
        d.enviar(i, datetime.now())
        time.sleep(0.005)
    d.esperar_libre()
    d.detener()
    assert vistos[-1] == 19       # siempre termina con el mas reciente
    assert len(vistos) < 20       # y se salto algunos
    assert d.fps > 0


def test_error_en_la_deteccion_se_informa():
    def falla(f):
        raise ValueError("modelo roto")

    d = DetectorEnHilo(falla)
    d.enviar(1, datetime.now())
    with pytest.raises(RuntimeError, match="modelo roto"):
        d.esperar_libre()
    d.detener()
