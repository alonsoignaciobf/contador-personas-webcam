"""Lee marcadores ArUco del dorsal y los deja pegados al id de cada persona.

Idea (paso 2 del plan de carreras):
  1. Despues de cada deteccion se busca el marcador SOLO dentro de la caja de cada
     persona (un recorte chico), no en toda la imagen: es liviano y el marcador
     queda asignado a esa persona desde el principio.
  2. Cada lectura es un "voto" para el id que da el seguidor. Se juntan los votos
     de todas las detecciones (antes y despues de la linea, marcador de adelante o
     de atras: son el mismo numero). El dorsal de la persona es el mas votado.
  3. Asi, si alguien queda tapado justo al cruzar, igual se sabe quien era porque
     el seguidor mantiene su id y el marcador ya se habia leido antes.

Si se da una tabla de inscritos (CSV con columnas marcador;dorsal), el numero
del marcador se traduce a numero de dorsal. Sin tabla, el dorsal es el numero
del marcador.

No hay reconocimiento facial: solo se leen los cuadros negros y blancos del
marcador. No se guardan imagenes. Es logica pura y se prueba con imagenes
sinteticas en tests/test_dorsales.py.
"""

import csv
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

# --- Constantes ajustables (valores de partida, NO medidos con personas reales) ---
DICCIONARIO = "DICT_4X4_250"   # 4x4 = celdas grandes, se lee desde mas lejos. 250 marcadores (0 a 249).
                               # Para ~4.000 corredores ver docs/dorsales.md (otro diccionario o tabla)
AMPLIAR_CAJA = 0.10            # agranda el recorte un 10 % por lado (el marcador puede quedar en el borde)
LADO_MINIMO_RECORTE = 160      # si el recorte es mas chico, se agranda antes de buscar (marcadores chicos)
LEER_CADA_N = 1                # buscar marcadores cada N detecciones (1 = en todas)
MIN_VOTOS = 1                  # lecturas minimas para dar un dorsal. Con pocos FPS se puede leer 1 sola vez
MIN_PROPORCION = 0.6           # el mas votado debe tener al menos este % de los votos (si no: dudoso)
SEPARADOR_CSV = ";"
CODIFICACION_CSV = "utf-8-sig"


def crear_detector(diccionario: str = DICCIONARIO) -> cv2.aruco.ArucoDetector:
    if not hasattr(cv2.aruco, diccionario):
        raise ValueError(f"diccionario ArUco desconocido: {diccionario} (ej. DICT_4X4_250)")
    dic = cv2.aruco.getPredefinedDictionary(getattr(cv2.aruco, diccionario))
    return cv2.aruco.ArucoDetector(dic, cv2.aruco.DetectorParameters())


def leer_marcadores(detector, imagen) -> list[tuple[int, tuple[float, float]]]:
    """Busca marcadores en una imagen. Devuelve [(numero, (cx, cy))] en coordenadas de la imagen."""
    gris = imagen if imagen.ndim == 2 else cv2.cvtColor(imagen, cv2.COLOR_BGR2GRAY)
    esquinas, ids, _ = detector.detectMarkers(gris)
    if ids is None:
        return []
    return [(int(i), tuple(map(float, e.reshape(4, 2).mean(axis=0)))) for i, e in zip(ids.ravel(), esquinas)]


def caja_ampliada(p, ancho: int, alto: int, ampliar: float = AMPLIAR_CAJA) -> tuple[int, int, int, int]:
    dx, dy = (p.x2 - p.x1) * ampliar, (p.y2 - p.y1) * ampliar
    return (max(int(p.x1 - dx), 0), max(int(p.y1 - dy), 0),
            min(int(p.x2 + dx), ancho), min(int(p.y2 + dy), alto))


def marcadores_por_persona(detector, frame, personas: list) -> list[tuple[int, ...]]:
    """Para cada persona (con .x1 .y1 .x2 .y2 y .centro) devuelve los numeros de marcador vistos
    en su caja. Si un marcador cae en la caja de dos personas (grupo apretado), se le asigna
    solo a la persona cuyo centro esta mas cerca del marcador."""
    alto, ancho = frame.shape[:2]
    candidatos: dict[int, list[tuple[float, int]]] = {}    # numero -> [(distancia, indice persona)]
    for i, p in enumerate(personas):
        x1, y1, x2, y2 = caja_ampliada(p, ancho, alto)
        if x2 - x1 < 8 or y2 - y1 < 8:
            continue
        recorte = frame[y1:y2, x1:x2]
        escala = max(1.0, LADO_MINIMO_RECORTE / min(recorte.shape[:2]))
        if escala > 1.0:
            recorte = cv2.resize(recorte, None, fx=escala, fy=escala, interpolation=cv2.INTER_LINEAR)
        for numero, (cx, cy) in leer_marcadores(detector, recorte):
            mx, my = x1 + cx / escala, y1 + cy / escala
            dist = ((mx - p.centro[0]) ** 2 + (my - p.centro[1]) ** 2) ** 0.5
            candidatos.setdefault(numero, []).append((dist, i))
    salida: list[list[int]] = [[] for _ in personas]
    for numero, lista in candidatos.items():
        _, i = min(lista)
        salida[i].append(numero)
    return [tuple(sorted(m)) for m in salida]


def cargar_inscritos(ruta: Path) -> dict[int, str]:
    """Lee un CSV (; y utf-8-sig) con columnas 'marcador' y 'dorsal' (puede tener mas columnas,
    como categoria o distancia, que aqui no se usan). Devuelve {marcador: dorsal}."""
    tabla: dict[int, str] = {}
    with open(ruta, newline="", encoding=CODIFICACION_CSV) as f:
        for n, fila in enumerate(csv.DictReader(f, delimiter=SEPARADOR_CSV), start=2):
            try:
                marcador = int(fila["marcador"])
                dorsal = fila["dorsal"].strip()
            except (KeyError, TypeError, ValueError):
                raise ValueError(f"{ruta}: la fila {n} debe tener columnas 'marcador' (numero) y 'dorsal'")
            if marcador in tabla:
                raise ValueError(f"{ruta}: el marcador {marcador} esta repetido (fila {n})")
            tabla[marcador] = dorsal
    return tabla


@dataclass
class Voto:
    dorsal: str            # "" si no hay lecturas suficientes
    votos: int             # lecturas del dorsal ganador
    total: int             # lecturas de cualquier marcador para esa persona
    dudoso: bool           # hubo lecturas de otros marcadores (revisar a mano)


@dataclass
class VotacionDorsales:
    """Junta las lecturas de marcador de cada id del seguidor y entrega el dorsal mas votado."""
    inscritos: dict[int, str] | None = None
    min_votos: int = MIN_VOTOS
    min_proporcion: float = MIN_PROPORCION
    _votos: dict[int, Counter] = field(default_factory=dict)

    def agregar(self, id_: int, marcadores) -> None:
        if marcadores:
            self._votos.setdefault(id_, Counter()).update(marcadores)

    def a_dorsal(self, marcador: int) -> str:
        if self.inscritos is None:
            return str(marcador)
        return self.inscritos.get(marcador, f"?{marcador}")   # marcador que no esta en la tabla

    def voto(self, id_: int) -> Voto:
        conteo = self._votos.get(id_)
        if not conteo:
            return Voto("", 0, 0, False)
        total = sum(conteo.values())
        (marcador, votos), *resto = conteo.most_common()
        empate = bool(resto) and resto[0][1] == votos
        dudoso = bool(resto)
        if votos < self.min_votos or votos / total < self.min_proporcion or empate:
            return Voto("", votos, total, True)
        return Voto(self.a_dorsal(marcador), votos, total, dudoso)

    def dorsal(self, id_: int) -> str:
        return self.voto(id_).dorsal

    def lecturas_texto(self, id_: int) -> str:
        """Ej. '7 x5, 3 x2' (marcador y cuantas veces se leyo), para la lista de revision."""
        return ", ".join(f"{m} x{n}" for m, n in self._votos.get(id_, Counter()).most_common())


def dibujar_dorsales(frame, personas: list, votacion: VotacionDorsales) -> None:
    """Escribe el dorsal bajo la etiqueta de id de cada persona (sin tildes)."""
    for p in personas:
        v = votacion.voto(p.id)
        if v.total == 0:
            continue
        texto = f"dorsal {v.dorsal}" if v.dorsal else "dorsal ?"
        y = min(p.y1 + 20, frame.shape[0] - 4)
        cv2.putText(frame, texto, (p.x1 + 4, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 4)
        cv2.putText(frame, texto, (p.x1 + 4, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)


def imagen_marcador(numero: int, lado: int, diccionario: str = DICCIONARIO, borde: float = 0.25) -> np.ndarray:
    """Marcador en escala de grises con borde blanco alrededor (sin borde blanco no se lee).
    borde: ancho del margen blanco como fraccion del lado del marcador."""
    dic = cv2.aruco.getPredefinedDictionary(getattr(cv2.aruco, diccionario))
    m = cv2.aruco.generateImageMarker(dic, numero, lado)
    b = int(lado * borde)
    return cv2.copyMakeBorder(m, b, b, b, b, cv2.BORDER_CONSTANT, value=255)
