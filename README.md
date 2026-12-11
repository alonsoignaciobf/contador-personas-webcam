# Contador de personas con webcam

Sistema de visión por computador que registra **quién entra y quién sale** por una línea virtual, **a qué hora** y **cuánto se demoró** entre la entrada y la salida, usando solo una webcam común. Al cerrar, genera un **reporte PDF** con una fila por persona.

Es la base de un objetivo mayor: **cronometrar corredores en carreras de 3 y 6 km** usando webcams en la partida y en la meta, sin chips ni hardware especial.

> Estado: prototipo funcional (etapas E1 a E6). Falta validarlo en terreno contra un conteo manual (E7).

## Cómo funciona

1. **Detección**: YOLOv8n (modelo liviano, corre en CPU) encuentra personas en cada cuadro.
2. **Seguimiento**: cada persona recibe un id que se mantiene entre cuadros. Por defecto se usa un seguidor simple por cercanía y velocidad, que funciona aunque la detección vaya a pocos FPS en CPU; también se puede usar ByteTrack (`--seguidor bytetrack`).
3. **Cruce**: cuando el centro de una persona cruza la línea virtual entre dos cuadros, se detecta un cruce (entra o sale). Una franja de tolerancia a cada lado de la línea (`--margen`) evita contar a quien se mueve encima de ella.
4. **Dorsal**: si la persona lleva un marcador ArUco en el dorsal, se lee dentro de su caja y queda pegado a su id por votación, aunque después la tapen al cruzar ([docs/dorsales.md](docs/dorsales.md)).
5. **Registro por persona**: al entrar se abre una fila con la hora de entrada (con milisegundos); al salir se completa con la hora de salida y la demora. Una salida de alguien que no entró antes se ignora. Quien entró y no salió antes de cerrar queda "sin salida". Cada fila tiene un campo de dorsal (para la etapa de carreras).
6. **Reporte**: al cerrar se imprime la lista en la terminal y se guarda un PDF con tablas en blanco y negro (y, opcional, un CSV para Excel).

## Privacidad

- El sistema **no guarda imágenes, video ni rostros**: solo procesa los cuadros en memoria. No hay reconocimiento facial.
- Solo se registran horas de entrada y salida, y el id (o dorsal) de cada persona.
- Los reportes (`reportes/`), los datos (`data/`, `*.csv`) y los videos están excluidos del repositorio.

## Tecnologías

Python 3.12 · OpenCV · Ultralytics (YOLOv8 + ByteTrack) · PyTorch (CPU) · ReportLab · pytest

## Estructura

```
├── src/
│   ├── e1_camara_fps.py          E1: webcam con FPS
│   ├── e2_detectar_personas.py   E2: detección de personas
│   ├── e3_seguimiento.py         E3: seguimiento con id
│   ├── e4_linea_conteo.py        E4: línea virtual, conteo y sentido
│   ├── e5_registro_panel.py      E5: entrada y salida por persona, panel en pantalla
│   ├── contador_personas.py      E6: programa completo con PDF
│   ├── linea.py                  lógica de cruce de la línea
│   ├── dorsales.py               lectura de marcadores ArUco y votación del dorsal
│   ├── generar_marcadores.py     PDF con marcadores para imprimir (pruebas)
│   ├── reasociar.py              ids estables aunque la detección vaya lenta
│   ├── hilo_deteccion.py         detección en un hilo aparte (ventana fluida)
│   ├── registro.py               fila por persona (entrada, salida, demora) y CSV
│   └── reporte_pdf.py            reporte PDF
├── tests/                        pruebas con datos sintéticos y generador de video
├── docs/                         guías (prueba en terreno)
├── requirements.txt
└── README.md
```

## Instalación (Windows / PowerShell)

```powershell
git clone <url-del-repositorio>
cd contador-personas-webcam
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Uso

```powershell
python src/contador_personas.py                    # webcam 0, línea vertical al centro
python src/contador_personas.py --exportar         # además guarda un CSV
python src/generar_marcadores.py                   # marcadores de prueba para el dorsal (PDF en marcadores/)
python src/contador_personas.py --help             # todas las opciones
```

La ventana se ve fluida porque la detección corre en un hilo aparte. Si la detección va lenta (el panel muestra "FPS deteccion"), el modelo trabaja por defecto con imágenes de 320 px; `--tamano 416` o `640` detecta mejor a personas lejanas pero es más lento.

Se cierra con **ESC**. El reporte queda en `reportes/reporte_<fecha>_<hora>.pdf`. La guía para una prueba real está en [docs/prueba_lab.md](docs/prueba_lab.md).

Cada etapa también se puede ejecutar por separado (`python src/e1_camara_fps.py`, etc.). Todos aceptan `--video archivo.mp4` en vez de la webcam.

## Pruebas

```powershell
python -m pytest
python tests/video_sintetico.py                                  # crea video_sintetico.mp4
python src/contador_personas.py --video video_sintetico.mp4      # esperado: entran 2; la salida de quien no entró se ignora
python tests/video_sintetico.py --ida-vuelta --salida video_ida_vuelta.mp4   # 1 persona entra y sale: 1 fila con demora
python tests/video_sintetico.py --cerca --salida video_cerca.mp4  # personas cortadas abajo, como la webcam del notebook
python src/contador_personas.py --video video_cerca.mp4 --tiempo-real   # igual que la webcam: salta cuadros
python tests/video_sintetico.py --marcadores --salida video_marcadores.mp4
python src/contador_personas.py --video video_marcadores.mp4   # filas con dorsal 7 y 25 (el 12 solo sale)
```

`python -m pytest` incluye una prueba completa con YOLO sobre ambos videos (se salta si no está `yolov8n.pt`).

## Hoja de ruta

- [x] E0: repositorio y entorno
- [x] E1: webcam con FPS
- [x] E2: detección de personas
- [x] E3: seguimiento con id
- [x] E4: línea virtual con conteo y sentido
- [x] E5: registro de entrada y salida por persona y panel en pantalla
- [x] E6: reporte PDF al cerrar (entrada, salida y demora por persona) y CSV opcional
- [ ] E7: validación contra un conteo manual
- [ ] E8: dos líneas (partida y meta) con reloj común e identificación de corredores

## Autor

Alonso Barra — estudiante de Ingeniería Civil Informática UBB.
