# Contador de personas con webcam

Sistema de visión por computador que **cuenta cuántas personas cruzan una línea virtual**, **en qué sentido** y **a qué hora**, usando solo una webcam común. Al cerrar, genera un **reporte PDF** con el resumen por intervalo de tiempo.

Es la base de un objetivo mayor: **cronometrar corredores en carreras de 3 y 6 km** usando webcams en la partida y en la meta, sin chips ni hardware especial.

> Estado: prototipo funcional (etapas E1 a E6). Falta validarlo en terreno contra un conteo manual (E7).

## Cómo funciona

1. **Detección**: YOLOv8n (modelo liviano, corre en CPU) encuentra personas en cada cuadro.
2. **Seguimiento**: cada persona recibe un id que se mantiene entre cuadros. Por defecto se usa un seguidor simple por cercanía y velocidad, que funciona aunque la detección vaya a pocos FPS en CPU; también se puede usar ByteTrack (`--seguidor bytetrack`).
3. **Conteo**: cuando el centro de una persona cruza la línea virtual entre dos cuadros, se registra un cruce con su sentido. Si alguien entra y luego sale, son 2 cruces. Una franja de tolerancia a cada lado de la línea (`--margen`) evita contar a quien se mueve encima de ella.
4. **Registro**: cada cruce se guarda en memoria con id, línea, sentido, hora (con milisegundos) y un campo de dorsal (para la etapa de carreras).
5. **Reporte**: al cerrar se imprime un resumen y se guarda un PDF (y, opcional, un CSV para Excel).

## Privacidad

- El sistema **no guarda imágenes, video ni rostros**: solo procesa los cuadros en memoria. No hay reconocimiento facial.
- Solo se registran horas, sentidos y conteos.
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
│   ├── e5_registro_panel.py      E5: registro con hora y panel en pantalla
│   ├── contador_personas.py      E6: programa completo con resumen y PDF
│   ├── linea.py                  lógica de cruce de la línea
│   ├── reasociar.py              ids estables aunque la detección vaya lenta
│   ├── hilo_deteccion.py         detección en un hilo aparte (ventana fluida)
│   ├── registro.py               eventos, resumen y CSV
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
python src/contador_personas.py --help             # todas las opciones
```

La ventana se ve fluida porque la detección corre en un hilo aparte. Si la detección va lenta (el panel muestra "FPS deteccion"), el modelo trabaja por defecto con imágenes de 320 px; `--tamano 416` o `640` detecta mejor a personas lejanas pero es más lento.

Se cierra con **ESC**. El reporte queda en `reportes/reporte_<fecha>_<hora>.pdf`. La guía para una prueba real está en [docs/prueba_lab.md](docs/prueba_lab.md).

Cada etapa también se puede ejecutar por separado (`python src/e1_camara_fps.py`, etc.). Todos aceptan `--video archivo.mp4` en vez de la webcam.

## Pruebas

```powershell
python -m pytest
python tests/video_sintetico.py                                  # crea video_sintetico.mp4
python src/contador_personas.py --video video_sintetico.mp4      # esperado: 3 cruces (2 entra, 1 sale)
python tests/video_sintetico.py --cerca --salida video_cerca.mp4  # personas cortadas abajo, como la webcam del notebook
python src/contador_personas.py --video video_cerca.mp4 --tiempo-real   # igual que la webcam: salta cuadros
```

`python -m pytest` incluye una prueba completa con YOLO sobre ambos videos (se salta si no está `yolov8n.pt`).

## Hoja de ruta

- [x] E0: repositorio y entorno
- [x] E1: webcam con FPS
- [x] E2: detección de personas
- [x] E3: seguimiento con id
- [x] E4: línea virtual con conteo y sentido
- [x] E5: registro de cruces con hora y panel en pantalla
- [x] E6: resumen al cerrar, reporte PDF y CSV opcional
- [ ] E7: validación contra un conteo manual
- [ ] E8: dos líneas (partida y meta) con reloj común e identificación de corredores

## Autor

Alonso Barra — estudiante de Ingeniería Civil Informática UBB.
