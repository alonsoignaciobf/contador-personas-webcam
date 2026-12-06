"""Corre la deteccion en un hilo aparte para que la ventana no se trabe.

El hilo principal lee la camara y muestra cada cuadro apenas llega. El hilo
de deteccion toma siempre el cuadro MAS RECIENTE (descarta los que no
alcanzo a procesar) y deja su resultado listo para el hilo principal.
Asi el video se ve fluido aunque la deteccion vaya mas lenta.
"""

import threading
import time
from collections.abc import Callable
from datetime import datetime
from typing import Any

# --- Constantes ajustables ---
SUAVIZADO_FPS = 0.9            # igual que en E1


class DetectorEnHilo:
    def __init__(self, funcion: Callable[[Any], Any]):
        """funcion(frame) -> resultado. Se llama siempre desde el hilo de deteccion."""
        self._funcion = funcion
        self._cond = threading.Condition()
        self._pendiente: tuple[Any, datetime] | None = None
        self._resultado: tuple[Any, datetime] | None = None
        self._ocupado = False
        self._activo = True
        self._error: BaseException | None = None
        self.fps = 0.0
        self._hilo = threading.Thread(target=self._trabajar, daemon=True)
        self._hilo.start()

    def enviar(self, frame, hora: datetime) -> None:
        """Deja un cuadro para detectar. Si habia otro esperando, lo reemplaza."""
        with self._cond:
            self._pendiente = (frame, hora)
            self._cond.notify()

    def esperar_libre(self) -> None:
        """Bloquea hasta que no quede trabajo pendiente (sirve para procesar un video cuadro a cuadro)."""
        with self._cond:
            while (self._pendiente is not None or self._ocupado) and self._activo:
                self._cond.wait(0.05)
        self._revisar_error()

    def tomar_resultado(self) -> tuple[Any, datetime] | None:
        """Devuelve (resultado, hora del cuadro) si hay uno nuevo; si no, None."""
        self._revisar_error()
        with self._cond:
            r, self._resultado = self._resultado, None
            return r

    def detener(self) -> None:
        with self._cond:
            self._activo = False
            self._cond.notify_all()
        self._hilo.join(timeout=5)

    def _revisar_error(self) -> None:
        if self._error is not None:
            raise RuntimeError(f"Fallo la deteccion: {self._error}") from self._error

    def _trabajar(self) -> None:
        while True:
            with self._cond:
                while self._pendiente is None and self._activo:
                    self._cond.wait()
                if not self._activo:
                    return
                frame, hora = self._pendiente
                self._pendiente = None
                self._ocupado = True
            t0 = time.perf_counter()
            try:
                resultado = self._funcion(frame)
            except BaseException as e:  # se informa en el hilo principal
                with self._cond:
                    self._error, self._activo, self._ocupado = e, False, False
                    self._cond.notify_all()
                return
            duracion = time.perf_counter() - t0      # FPS que alcanzaria la deteccion sola
            if duracion > 0:
                inst = 1.0 / duracion
                self.fps = inst if self.fps == 0 else SUAVIZADO_FPS * self.fps + (1 - SUAVIZADO_FPS) * inst
            with self._cond:
                self._resultado = (resultado, hora)
                self._ocupado = False
                self._cond.notify_all()
