"""E6: registra quien entra y quien sale, a que hora y cuanto se demora. Al cerrar
imprime el resumen y guarda un reporte PDF.

Uso tipico (prueba en una puerta):
    python src/contador_personas.py
    python src/contador_personas.py --linea 0,0.6,1,0.6 --sentidos entra,sale
    python src/contador_personas.py --exportar          # ademas guarda 2 CSV: por persona y cruces
    python src/contador_personas.py --sin-pdf           # no genera el PDF
    python src/contador_personas.py --tamano 416        # detecta mejor de lejos, pero mas lento
    python src/contador_personas.py --margen 0.08       # franja de tolerancia mas ancha junto a la linea
    python src/contador_personas.py --video prueba.mp4 --tiempo-real   # el video se comporta como la webcam

Dorsales: despues de cada deteccion se buscan marcadores ArUco solo dentro de la
caja de cada persona y se "votan" por id (ver src/dorsales.py y docs/dorsales.md).
Cada cruce lleva el dorsal votado hasta ese momento. El dorsal es lo que identifica a la
persona: si el seguidor la pierde a mitad de imagen, el id nuevo hereda su dorsal; si
sale de la imagen y vuelve, se le vuelve a leer el marcador. Al cerrar, todas las filas
se rehacen con el dorsal final (se unen entrada y salida del mismo dorsal aunque el id
haya cambiado) y se imprime una lista para revisar a mano (sobre todo, filas SIN DORSAL).
    python src/contador_personas.py --inscritos data/inscritos.csv   # traduce marcador ArUco -> dorsal
    python src/contador_personas.py --sin-dorsales                   # no busca marcadores

Cada persona es una fila: hora de entrada, hora de salida y demora. Un "sale"
de alguien que no entro antes se ignora (solo se avisa en la terminal). Quien
entro y no salio antes de cerrar queda "sin salida".

Velocidad: la ventana se muestra fluida y la deteccion corre en otro hilo con
el cuadro mas reciente. El panel muestra ambos FPS ("video" y "deteccion").
Con el seguidor "simple" (por defecto) los cruces se siguen contando aunque
la deteccion vaya lenta, mientras la persona no avance entre dos detecciones
mas de ~0.8 veces su altura en la imagen.

Se cierra con ESC, con la X de la ventana o con Ctrl+C en la terminal: en
todos los casos imprime el resumen y guarda el PDF en la carpeta reportes/.
El PDF y el CSV solo tienen horas de entrada y salida. No se guardan imagenes ni video.
"""

import argparse
import itertools
import sys
import time
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
from ultralytics import YOLO

from e1_camara_fps import abrir_fuente, actualizar_fps, ventana_cerrada
from e2_detectar_personas import detectar_personas
from dataclasses import replace

from cruces_marcador import ORDEN, TrayectoriasMarcador, combinar
from dorsales import DICCIONARIO, LEER_CADA_N, HerenciaDorsales, VotacionDorsales, cargar_inscritos, \
    crear_detector, dibujar_dorsales, leer_en_cuadro
from e3_seguimiento import PersonaSeguida, dibujar_seguidas, seguir_personas
from e4_linea_conteo import dibujar_linea, parsear_sentidos
from e5_registro_panel import dibujar_panel
from hilo_deteccion import DetectorEnHilo
from linea import MARGEN_RELATIVO, linea_desde_relativa, parsear_linea
from reasociar import ReasociadorIds
from registro import RegistroPersonas, demora_texto, hora_ms
from reporte_pdf import CARPETA_REPORTES, DatosSesion, generar_pdf, nombre_archivo

# --- Constantes ajustables ---
INDICE_CAMARA = 0
MODELO = "yolov8n.pt"
CONFIANZA_MINIMA = 0.4                  # valor de partida, NO medido: ajustar en la prueba real
TAMANO_MODELO = 320                     # lado de la imagen para YOLO: 320 es ~2-3 veces mas rapido
                                        # que 640, pero ve peor a personas lejanas (no medido aqui)
SEGUIDOR = "simple"                     # "simple" (aguanta pocos FPS) o "bytetrack" (mejor con muchos FPS)
LINEA_RELATIVA = "0.5,0,0.5,1"          # vertical al centro: sentido 1 = izquierda a derecha
NOMBRE_LINEA = "entrada"                # nombre interno de la linea (ya no sale en el reporte)
SENTIDOS = "entra,sale"                 # el primero es la entrada (lado hacia donde apunta la flecha)
ULTIMAS_PERSONAS = 5
SEGUNDOS_VISTA = 1.0                    # cada cuanto se recalculan en vivo los cruces estimados por marcador
NOMBRE_VENTANA = "Contador de personas (ESC para salir)"
TECLA_ESC = 27


_ids_temporales = itertools.count(1)


def detectar_simple(modelo, frame, confianza: float, tamano: int) -> list[PersonaSeguida]:
    """Solo deteccion (E2): cada persona sale con un id temporal unico. El id real
    lo pone despues ReasociadorIds uniendo por cercania con la deteccion anterior."""
    personas = detectar_personas(modelo, frame, confianza, tamano)
    return [PersonaSeguida(next(_ids_temporales), x1, y1, x2, y2, c) for x1, y1, x2, y2, c in personas]


def precalentar(modelo, cap, confianza: float, tamano: int) -> None:
    """Hace una deteccion de prueba con un cuadro negro ANTES de empezar a contar.
    La primera deteccion de YOLO tarda varios segundos (en este PC 6 a 8 s); si se hace
    con la camara ya andando, quien pasa en esos segundos no se ve y no se cuenta."""
    ancho = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)) or 640
    alto = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) or 480
    print("Preparando el modelo (la primera deteccion tarda unos segundos) ...")
    t0 = time.perf_counter()
    detectar_personas(modelo, np.zeros((alto, ancho, 3), np.uint8), confianza, tamano)
    print(f"Modelo listo en {time.perf_counter() - t0:.1f} s.")


def crear_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Registra quien entra y sale, a que hora y cuanto se demora; "
                                            "guarda un reporte PDF al cerrar.")
    p.add_argument("--camara", type=int, default=INDICE_CAMARA, help="indice de la webcam")
    p.add_argument("--video", help="ruta a un video (en vez de la webcam)")
    p.add_argument("--tiempo-real", action="store_true",
                   help="con --video: reproduce a su velocidad real y salta cuadros como con la webcam")
    p.add_argument("--modelo", default=MODELO, help="archivo del modelo YOLO")
    p.add_argument("--confianza", type=float, default=CONFIANZA_MINIMA, help="confianza minima (0 a 1)")
    p.add_argument("--tamano", type=int, default=TAMANO_MODELO,
                   help="lado de la imagen para el modelo (multiplo de 32: 320, 416, 640)")
    p.add_argument("--seguidor", choices=["simple", "bytetrack"], default=SEGUIDOR,
                   help="simple: une por cercania (recomendado con pocos FPS); bytetrack: el de ultralytics")
    p.add_argument("--linea", default=LINEA_RELATIVA, help="x1,y1,x2,y2 relativos (0 a 1)")
    p.add_argument("--margen", type=float, default=MARGEN_RELATIVO,
                   help="franja de tolerancia a cada lado de la linea, fraccion del lado menor de la imagen "
                        "(subir si cuenta de mas a quien se mueve sobre la linea)")
    p.add_argument("--sentidos", default=SENTIDOS, help="nombres de entrada y salida: entra,sale")
    p.add_argument("--ultimos", type=int, default=ULTIMAS_PERSONAS, help="personas que muestra el panel")
    p.add_argument("--carpeta", default=CARPETA_REPORTES, help="carpeta donde se guardan PDF y CSV")
    p.add_argument("--exportar", action="store_true", help="ademas guarda 2 CSV: uno por persona y otro con todos los cruces "
                        "(para validar_conteo.py y tiempos_carrera.py). Apagado por defecto")
    p.add_argument("--sin-pdf", action="store_true", help="no genera el reporte PDF al cerrar")
    p.add_argument("--sin-dorsales", action="store_true", help="no busca marcadores ArUco en el dorsal")
    p.add_argument("--diccionario", default=DICCIONARIO, help="diccionario ArUco de los marcadores")
    p.add_argument("--leer-cada", type=int, default=LEER_CADA_N,
                   help="buscar marcadores cada N detecciones (subir si el PC va lento)")
    p.add_argument("--solo-cajas", action="store_true",
                   help="buscar marcadores solo dentro de la caja de cada persona (mas liviano). Por "
                        "defecto tambien se busca en toda la imagen, para no perder gente en grupos")
    p.add_argument("--inscritos", help="CSV con columnas marcador;dorsal para traducir marcador a dorsal")
    p.add_argument("--sin-ventana", action="store_true", help="no muestra ventana (salir con Ctrl+C)")
    return p


class LectorEnDeteccion:
    """Agrega a cada persona los marcadores ArUco vistos en su caja y, con toda_imagen, busca
    tambien en la imagen completa (grupos). Corre en el hilo de deteccion (justo despues de
    YOLO) para no trabar la ventana. Lee cada 'cada' detecciones.
    Devuelve (personas, avistamientos [(numero, (x, y))])."""

    def __init__(self, diccionario: str, cada: int, toda_imagen: bool = True):
        self._detector = crear_detector(diccionario)
        self._cada = cada
        self._toda_imagen = toda_imagen
        self._n = 0

    def __call__(self, frame, personas: list) -> tuple[list, list]:
        self._n += 1
        if (self._n - 1) % self._cada or (not personas and not self._toda_imagen):
            return personas, []
        lecturas, avistamientos = leer_en_cuadro(self._detector, frame, personas, self._toda_imagen)
        return [replace(p, marcadores=m) for p, m in zip(personas, lecturas)], avistamientos


def con_marcadores(registro: RegistroPersonas, votacion: VotacionDorsales,
                   trayectorias: TrayectoriasMarcador | None,
                   ahora: datetime | None = None) -> RegistroPersonas:
    """Registro con el dorsal final de cada id y, si hay trayectorias de marcadores, con los
    cruces estimados por marcador (grupos: ver cruces_marcador.py). `ahora` solo en vivo."""
    final = registro.reconstruir(votacion.dorsal)
    if trayectorias is None:
        return final
    return RegistroPersonas.desde_cruces(combinar(final.cruces, trayectorias.estimaciones(ahora)),
                                         (registro.entra, registro.sale))


def avisar_estimados(antes: RegistroPersonas, despues: RegistroPersonas) -> None:
    """Imprime los cruces estimados por marcador que aparecieron recien."""
    vistos = {(c.dorsal, c.sentido, c.metodo) for c in antes.cruces if c.metodo}
    for c in despues.cruces:
        if c.metodo and (c.dorsal, c.sentido, c.metodo) not in vistos:
            como = "dorsal asignado a un cruce sin dorsal" if c.metodo == ORDEN else f"hora estimada: {c.metodo}"
            print(f"{hora_ms(c.hora)}  dorsal {c.dorsal}  {c.sentido}  ({como})")


def cerrar_con_dorsales(registro: RegistroPersonas, votacion: VotacionDorsales,
                        trayectorias: TrayectoriasMarcador | None = None
                        ) -> tuple[RegistroPersonas, list[str]]:
    """Al cerrar: rehace todas las filas con el dorsal FINAL de cada id (todas sus lecturas,
    tambien las de despues de cruzar, y lo heredado). Asi se unen la entrada y la salida del
    mismo dorsal aunque el id haya cambiado (p. ej. salio de la imagen y volvio). Devuelve el
    registro nuevo y la lista para revisar a mano: cruces SIN DORSAL, dorsal heredado (no se
    volvio a leer) o con lecturas de otro marcador."""
    final = con_marcadores(registro, votacion, trayectorias)
    revisar = [f"  {hora_ms(c.hora)}  {c.sentido:<5}  SIN DORSAL: cruce sin marcador leido (no tiene fila)"
               for c in final.cruces if not c.dorsal]
    revisar += [f"  {hora_ms(c.hora)}  {c.sentido:<5}  dorsal {c.dorsal}: "
                + ("dorsal asignado por cercania en el tiempo (grupo): confirmar" if c.metodo == ORDEN
                   else f"hora estimada con su marcador ({c.metodo}): confirmar")
                for c in final.cruces if c.metodo]
    for v in final.visitas:
        ids = [i for i in v.ids if i >= 0]
        votos = [votacion.voto(i) for i in ids]
        lecturas = votacion.lecturas_de(ids)
        con_dorsal = [x for x in votos if x.dorsal]
        if con_dorsal and all(x.heredado_de is not None for x in con_dorsal):
            motivo = "dorsal heredado (se perdio y no se volvio a leer): confirmar"
        elif any(x.dudoso for x in votos):
            motivo = "lecturas de mas de un marcador: confirmar"
        else:
            continue
        revisar.append(f"  entra {hora_ms(v.entrada)}  {v.nombre}  {motivo}  ({lecturas or 'sin lecturas'})")
    return final, revisar


def avisar_corregidas(antes: RegistroPersonas, despues: RegistroPersonas) -> None:
    """Imprime las filas que cambiaron al leer un marcador (p. ej. volvio a la imagen y su
    salida ahora se une con su entrada)."""
    viejas = {(v.dorsal, v.entrada, v.salida) for v in antes.visitas}
    for v in despues.visitas:
        if (v.dorsal, v.entrada, v.salida) not in viejas and v.dorsal:
            demora = f"  demora {demora_texto(v.demora)}" if v.salida else ""
            print(f"{hora_ms(v.salida or v.entrada)}  dorsal {v.dorsal}  reconocido de nuevo: "
                  f"entra {hora_ms(v.entrada)}" + (f"  sale {hora_ms(v.salida)}" if v.salida else "") + demora)


def anotar_cruce(registro: RegistroPersonas, id_: int, direccion: str, hora: datetime,
                 dorsal: str = "") -> None:
    """Pasa el cruce al registro e imprime en la terminal lo que paso con el."""
    v = registro.agregar(id_, direccion, hora, dorsal)
    texto = f"{hora_ms(hora)}  {'dorsal ' + dorsal if dorsal else 'sin dorsal'}  {direccion}"
    if not dorsal:
        print(f"{texto}  (no se registra hasta leer su marcador)")
    elif v is None:
        print(f"{texto}  (ignorado: sin entrada previa)" if direccion == registro.sale
              else f"{texto}  (ya habia entrado: vale la primera entrada)")
    elif v.salida:
        print(f"{texto}  demora {demora_texto(v.demora)}")
    else:
        print(texto)


def guardar_resultados(registro: RegistroPersonas, sesion: DatosSesion, args) -> None:
    """Imprime el resumen y guarda PDF/CSV segun las opciones."""
    print()
    print(registro.texto_resumen())
    carpeta = Path(args.carpeta)
    if not args.sin_pdf:
        ruta = generar_pdf(registro, sesion, carpeta / nombre_archivo(sesion.inicio))
        print(f"\nReporte PDF guardado en: {ruta}")
    if args.exportar:
        ruta = registro.exportar_csv(carpeta / nombre_archivo(sesion.inicio).replace(".pdf", ".csv"))
        print(f"CSV guardado en: {ruta}")
        ruta = registro.exportar_cruces_csv(carpeta / nombre_archivo(sesion.inicio).replace(".pdf", "_cruces.csv"))
        print(f"CSV de cruces guardado en: {ruta}")


def main() -> int:
    args = crear_parser().parse_args()
    try:
        rel = parsear_linea(args.linea)
        sentidos = parsear_sentidos(args.sentidos)
        if not 0 <= args.margen < 0.5:
            raise ValueError("--margen debe estar entre 0 y 0.5")
        if args.tamano < 32 or args.tamano % 32:
            raise ValueError("--tamano debe ser multiplo de 32 (ej. 320, 416, 640)")
        if args.leer_cada < 1:
            raise ValueError("--leer-cada debe ser al menos 1")
        lector = None if args.sin_dorsales else LectorEnDeteccion(args.diccionario, args.leer_cada,
                                                                  not args.solo_cajas)
        votacion = VotacionDorsales(inscritos=cargar_inscritos(Path(args.inscritos)) if args.inscritos else None)
        cap = abrir_fuente(args.camara, args.video)
    except (ValueError, RuntimeError, OSError) as e:
        print(f"ERROR: {e}")
        return 1

    print(f"Cargando modelo {args.modelo} ...")
    modelo = YOLO(args.modelo)
    precalentar(modelo, cap, args.confianza, args.tamano)
    registro = RegistroPersonas(sentidos)    # cruces de la camara (base)
    vista = registro                         # lo que se muestra: base + cruces estimados por marcador
    trayectorias = None                      # avistamientos de marcadores (se crea con la linea)
    t_vista = 0.0
    fuente = Path(args.video).name if args.video else f"webcam {args.camara}"
    inicio = datetime.now()
    linea = None
    personas = []
    reasociador = ReasociadorIds()           # mantiene el id si el seguidor lo pierde
    herencia = HerenciaDorsales()            # si igual cambia el id, el nuevo hereda el dorsal
    dorsal_al_cruzar: dict[int, str] = {}   # id que ya cruzo -> dorsal con que quedo registrado
    fps, t_prev = 0.0, time.perf_counter()
    fps_video = (cap.get(cv2.CAP_PROP_FPS) or 30.0) if args.video else 0.0
    t_inicio, n_cuadro = time.perf_counter(), 0
    if args.seguidor == "bytetrack":
        detectar = lambda f: seguir_personas(modelo, f, args.confianza, tamano=args.tamano)  # noqa: E731
    else:
        detectar = lambda f: detectar_simple(modelo, f, args.confianza, args.tamano)  # noqa: E731
    detector = DetectorEnHilo((lambda f: lector(f, detectar(f))) if lector else detectar)
    salida = "ESC para salir" if not args.sin_ventana else "Ctrl+C para salir"
    print(f"Contando desde las {inicio:%H:%M:%S}. {salida}.")
    try:
        while True:
            leido, frame = cap.read()
            if not leido:
                print("Fin del video o no llegan cuadros.")
                break
            hora_cuadro = datetime.now()
            if linea is None:
                alto, ancho = frame.shape[:2]
                linea = linea_desde_relativa(rel, ancho, alto, NOMBRE_LINEA, sentidos, args.margen)
                trayectorias = TrayectoriasMarcador(linea, ancho) if lector else None
            detector.enviar(frame.copy(), hora_cuadro)
            if args.video and args.tiempo_real:
                n_cuadro += 1                # espera hasta la hora del cuadro, como una camara
                time.sleep(max(0.0, t_inicio + n_cuadro / fps_video - time.perf_counter()))
            elif args.video:
                detector.esperar_libre()     # con un video se procesan todos los cuadros
            nuevo = detector.tomar_resultado()
            if nuevo:
                personas, hora_detectada = nuevo
                avistamientos = []
                if lector:
                    personas, avistamientos = personas
                for numero, centro in avistamientos:
                    trayectorias.agregar(votacion.a_dorsal(numero), centro, hora_detectada)
                personas = reasociador.actualizar(personas, (ancho, alto))
                for p in personas:
                    votacion.agregar(p.id, p.marcadores)   # votos antes de ver si cruzo
                if lector:
                    for nuevo, viejo in herencia.actualizar(personas, (ancho, alto), votacion):
                        print(f"dorsal {votacion.dorsal(nuevo)} recuperado (se perdio un momento y reaparecio)")
                    cambiados = [p.id for p in personas if p.id in dorsal_al_cruzar
                                 and votacion.dorsal(p.id) != dorsal_al_cruzar[p.id]]
                    if cambiados:
                        # cambio el dorsal de alguien que ya cruzo (p. ej. salio con id nuevo antes de
                        # que se le leyera el marcador): rehacer las filas con el dorsal nuevo
                        for i in cambiados:
                            dorsal_al_cruzar[i] = votacion.dorsal(i)
                        rehecho = registro.reconstruir(votacion.dorsal)
                        avisar_corregidas(registro, rehecho)
                        registro = rehecho
                for p in personas:
                    cruce = linea.actualizar(p.id, p.centro)
                    if cruce:
                        dorsal_al_cruzar[cruce.id] = votacion.dorsal(cruce.id)
                        anotar_cruce(registro, cruce.id, cruce.direccion, hora_detectada,
                                     votacion.dorsal(cruce.id))
                if not lector:
                    vista = registro
                elif time.perf_counter() - t_vista >= SEGUNDOS_VISTA:
                    nueva = con_marcadores(registro, votacion, trayectorias, hora_detectada)
                    avisar_estimados(vista, nueva)
                    vista, t_vista = nueva, time.perf_counter()
            fps, t_prev = actualizar_fps(fps, t_prev)
            if args.sin_ventana:
                continue
            dibujar_seguidas(frame, personas, mostrar_id=lector is None)   # con dorsales no se muestra el id
            if lector:
                dibujar_dorsales(frame, personas, votacion)
            dibujar_linea(frame, linea)
            dibujar_panel(frame, vista, fps, args.ultimos, detector.fps)
            cv2.imshow(NOMBRE_VENTANA, frame)
            if (cv2.waitKey(1) & 0xFF) == TECLA_ESC or ventana_cerrada(NOMBRE_VENTANA):
                break
    except KeyboardInterrupt:
        print("\nInterrumpido con Ctrl+C.")
    except RuntimeError as e:
        print(f"ERROR: {e}")
    finally:
        detector.detener()
        cap.release()
        if not args.sin_ventana:
            cv2.destroyAllWindows()
        if lector:
            antes = len(registro.visitas)
            registro, revisar = cerrar_con_dorsales(registro, votacion, trayectorias)
            print(f"Filas al cerrar (dorsales confirmados + horas estimadas): {antes} -> {len(registro.visitas)}")
            if revisar:
                print("Filas para revisar a mano:")
                print("\n".join(revisar))
        sesion = DatosSesion(inicio, datetime.now(), fuente)
        guardar_resultados(registro, sesion, args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
