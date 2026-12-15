# Contador de personas con webcam

Sistema de visión por computador en Python que, con **una webcam común y sin chips**, registra **quién entra y quién sale** por una línea virtual, **a qué hora** (con milisegundos) y **cuánto se demoró** entre la entrada y la salida. Al cerrar genera un **reporte PDF** con una fila por dorsal y, si se pide, un CSV para Excel.

Es la base de un objetivo mayor: **cronometrar a los corredores de la Gran Corrida UBB (3 km y 6 km)** con webcams en la partida y en la meta, identificando a cada corredor por un marcador impreso en su dorsal.

> **Estado (diciembre 2026):** prototipo funcional. Etapas E0 a E6 terminadas; lectura de dorsales con marcadores ArUco; herramientas de validación contra conteo manual (E7) y cálculo de tiempos de carrera desde el disparo (E8) implementadas. Todo está probado con datos y video sintéticos y hubo una prueba corta con webcam real (ver [Resultados medidos](#resultados-medidos)). **Falta la medición real de E7 y una prueba con corredores para E8.**
>
> Proyecto de Práctica Profesional I, Ingeniería Civil Informática.

---

## Índice

1. [Cómo funciona](#cómo-funciona)
2. [Arquitectura](#arquitectura)
3. [Instalación (Windows)](#instalación-windows--powershell)
4. [Uso](#uso)
5. [Qué entrega el programa](#qué-entrega-el-programa)
6. [Dorsales con marcador ArUco](#dorsales-con-marcador-aruco)
7. [Pruebas](#pruebas)
8. [Resultados medidos](#resultados-medidos)
9. [Validación en terreno (E7)](#validación-en-terreno-e7)
10. [Cronometraje de carreras (E8)](#cronometraje-de-carreras-e8)
11. [Privacidad](#privacidad)
12. [Limitaciones y trabajo futuro](#limitaciones-y-trabajo-futuro)
13. [Documentación](#documentación)

---

## Cómo funciona

```
 webcam ──► detección (YOLOv8n) ──► seguimiento (id) ──► cruce de línea ──► registro por dorsal ──► PDF / CSV
              │                        │                    │                    ▲
              │                        └── dorsal ArUco ────┴── votación ────────┘
              └── en un hilo aparte: la ventana se ve fluida aunque la detección sea lenta
```

1. **Detección**: YOLOv8n (el modelo más liviano de Ultralytics, corre en CPU) encuentra personas en cada cuadro.
2. **Seguimiento**: cada persona recibe un id que se mantiene entre cuadros. Por defecto se usa un seguidor propio (`src/reasociar.py`) que une detecciones por cercanía, velocidad y bordes de la imagen, y aguanta detecciones lentas en CPU. También se puede usar ByteTrack (`--seguidor bytetrack`), que funciona mejor con muchos cuadros por segundo.
3. **Cruce**: cuando el centro de una persona pasa de un lado al otro de la línea virtual se registra un cruce (`entra` o `sale`). Una franja de tolerancia a cada lado de la línea (`--margen`) evita contar varias veces a quien se mueve encima de ella.
4. **Dorsal**: si la persona lleva un marcador ArUco, se lee solo dentro de su caja y queda asociado a su id por votación, aunque al cruzar quede tapada. **El dorsal es la identidad de la persona**; el id del seguidor es solo un número interno que puede cambiar y no aparece en pantalla ni en los reportes.
5. **Registro por dorsal**: una fila por dorsal, con su primera entrada, su última salida y la demora. Una salida de un dorsal que no entró antes se ignora. Quien entró y no salió antes de cerrar queda "sin salida". Si la persona sale de la imagen y vuelve, apenas se le vuelve a leer el marcador sus cruces pasan a su fila. Un cruce sin marcador leído **no crea fila**: solo se cuenta aparte ("cruces sin dorsal") y va a la lista de revisión.
6. **Reporte**: al cerrar (ESC) se imprime el resumen en la terminal y se guarda el PDF (tablas en blanco y negro); con `--exportar`, también un CSV.

## Arquitectura

Un archivo por tema, con los parámetros ajustables como constantes al inicio de cada archivo. Cada etapa se puede ejecutar sola.

| Archivo | Responsabilidad |
|---|---|
| `src/verificar_entorno.py` | E0: revisa versiones de Python, OpenCV, PyTorch y Ultralytics; prueba la webcam (`--camara`) |
| `src/e1_camara_fps.py` | E1: abre la webcam o un video, muestra FPS, sale con ESC |
| `src/e2_detectar_personas.py` | E2: detección de personas con YOLOv8n (cajas y confianza) |
| `src/e3_seguimiento.py` | E3: seguimiento con id |
| `src/e4_linea_conteo.py` | E4: línea virtual con conteo y sentido |
| `src/e5_registro_panel.py` | E5: registro por persona y panel en pantalla |
| `src/contador_personas.py` | E6: **programa completo** (todo lo anterior + dorsales + PDF/CSV) |
| `src/linea.py` | Geometría del cruce y franja de tolerancia |
| `src/reasociar.py` | Seguidor simple: ids estables con pocos FPS |
| `src/hilo_deteccion.py` | Detección en un hilo aparte con el cuadro más reciente |
| `src/registro.py` | Una fila por dorsal (entrada, salida, demora) y CSV |
| `src/dorsales.py` | Lectura de marcadores ArUco por persona y votación del dorsal |
| `src/generar_marcadores.py` | PDF A4 con marcadores para imprimir |
| `src/reporte_pdf.py` | Reporte PDF de la sesión |
| `src/cruces_csv.py` | CSV con todos los cruces en orden (para validar y cronometrar) |
| `src/conteo_manual.py` | E7: conteo manual en la terminal con el mismo reloj (`e` entra, `s` sale, `d` disparo) |
| `src/validar_conteo.py` | E7: compara programa vs. conteo manual (error, aciertos, perdidos, de más) |
| `src/tiempos_carrera.py` | E8: clasificación por distancia y categoría con tiempo desde el disparo |
| `src/reporte_tiempos.py` | E8: PDF de la clasificación |
| `tests/` | Pruebas con pytest y generador de video sintético (`video_sintetico.py`) |
| `docs/` | Guías, informe de entrega y plantillas CSV (`docs/plantillas/`) |

Tecnologías: Python 3.12 · OpenCV (incluye ArUco) · Ultralytics YOLOv8 · PyTorch (CPU) · ReportLab · pytest.

## Instalación (Windows / PowerShell)

Requiere Python 3.12 (PyTorch exige 3.11 o superior) y Git.

```powershell
git clone https://github.com/alonsoignaciobf/contador-personas-webcam.git
cd contador-personas-webcam
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python src/verificar_entorno.py            # debe terminar con "TODO OK"
python src/verificar_entorno.py --camara   # abre la webcam (ESC para salir)
```

Si PowerShell bloquea la activación del entorno: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` y volver a activar. El modelo `yolov8n.pt` se descarga solo la primera vez que se ejecuta el contador.

## Uso

```powershell
python src/contador_personas.py                         # webcam 0, línea vertical al centro
python src/contador_personas.py --linea 0,0.6,1,0.6     # línea horizontal al 60 % del alto
python src/contador_personas.py --exportar              # además guarda un CSV
python src/contador_personas.py --video prueba.mp4 --tiempo-real   # un video que se comporta como la webcam
python src/contador_personas.py --help                  # todas las opciones
```

Se cierra con **ESC** (o la X de la ventana, o Ctrl+C). El reporte queda en `reportes/reporte_<fecha>_<hora>.pdf`. Antes de empezar, conviene cruzar uno mismo la línea una vez y revisar que el panel sume en "Entraron"; si suma al revés, usar `--sentidos sale,entra`.

### Opciones de `contador_personas.py`

| Opción | Por defecto | Para qué |
|---|---|---|
| `--camara N` | `0` | Índice de la webcam |
| `--video archivo` | — | Usa un video en vez de la webcam |
| `--tiempo-real` | apagado | Con `--video`, salta cuadros como pasaría con la webcam |
| `--modelo archivo` | `yolov8n.pt` | Modelo YOLO |
| `--confianza X` | `0.4` | Confianza mínima de la detección (valor de partida, no calibrado) |
| `--tamano N` | `320` | Lado de la imagen para YOLO: 320 es más rápido, 416/640 detecta mejor de lejos |
| `--seguidor` | `simple` | `simple` (aguanta pocos FPS) o `bytetrack` |
| `--linea x1,y1,x2,y2` | `0.5,0,0.5,1` | Línea en coordenadas relativas (0 a 1) |
| `--margen X` | `0.05` | Franja de tolerancia a cada lado de la línea (fracción del lado menor de la imagen) |
| `--sentidos a,b` | `entra,sale` | Nombre de cada sentido; el primero es la entrada (hacia donde apunta la flecha) |
| `--ultimos N` | `5` | Personas que muestra el panel |
| `--carpeta ruta` | `reportes` | Dónde se guardan PDF y CSV |
| `--exportar` | apagado | Guarda también dos CSV: uno por dorsal y `*_cruces.csv` con todos los cruces |
| `--sin-pdf` | apagado | No genera el PDF |
| `--sin-dorsales` | apagado | No busca marcadores ArUco |
| `--diccionario` | `DICT_5X5_1000` | Diccionario ArUco de los marcadores (0 a 999) |
| `--solo-cajas` | apagado | Busca marcadores solo dentro de la caja de cada persona (más liviano). Por defecto también busca en toda la imagen, para no perder gente en grupos |
| `--leer-cada N` | `1` | Busca marcadores cada N detecciones (para PC lentos) |
| `--inscritos archivo` | — | CSV `marcador;dorsal` para traducir marcador a número de dorsal |
| `--sin-ventana` | apagado | Sin ventana (se cierra con Ctrl+C) |

## Qué entrega el programa

**En pantalla:** la imagen con las cajas (todas del mismo color) y el dorsal de cada persona (`sin dorsal` si aún no se lee su marcador), la línea con una flecha hacia la entrada y un panel con FPS de video y de detección, cuántos están adentro, cuántos entraron y salieron, los últimos dorsales (`D7`) y cuántos cruces van sin dorsal.

**En la terminal**, cada cruce al momento y un resumen al cerrar:

```
=== Entradas y salidas ===            (ilustración referencial: datos simulados)
Entraron: 2
Salieron: 1
Sin salida: 1
    1. dorsal 7  entra 10:15:02.481  sale 10:16:10.115  0:01:07,6
    2. dorsal 12  entra 10:15:40.902  sin salida
Cruces sin dorsal leido (no registrados): entra 1, sale 0
```

**PDF** (`reportes/`): datos de la sesión (fecha, inicio, fin, duración, fuente de video) y una tabla N° / Dorsal / Entrada / Salida / Demora (una fila por dorsal) y la cantidad de cruces sin dorsal, en blanco y negro.

**CSV** (con `--exportar`), para Excel en español (`;`, coma decimal, `utf-8-sig`). El de dorsales:

```
n;dorsal;fecha;hora_entrada;hora_salida;demora_s        (ilustración referencial)
1;7;2026-12-09;10:15:02,481;10:16:10,115;67,634
2;12;2026-12-09;10:15:40,902;;
```

y `reporte_<fecha>_cruces.csv` con cada cruce (`n;fecha;hora;sentido;dorsal`), que es la entrada de la validación (E7) y del cronometraje (E8).

## Dorsales con marcador ArUco

Cada corredor lleva un marcador ArUco impreso (adelante y atrás). El programa lo busca **solo dentro de la caja de cada persona**, cuenta cada lectura como un voto para su id y, al cerrar, recalcula el dorsal de cada fila con todas las lecturas e imprime una **lista para revisar a mano** (cruces "SIN DORSAL", dorsales heredados sin confirmar o lecturas dudosas).

**El dorsal no se pierde aunque cambie el id:**
- Si la persona queda tapada a mitad de la imagen y reaparece con id nuevo, el id nuevo **hereda** el dorsal cuando hay un solo candidato cerca de donde se perdió.
- Si sale de la imagen y vuelve, no hereda nada (podría ser otra persona): se le vuelve a leer el marcador y, apenas se lee, su entrada y su salida quedan en su fila.
- No se usa la cara (privacidad) ni la ropa (en la carrera todos usan la misma polera): **solo el marcador**.

**Grupos:** si alguien del grupo no se registra al cruzar, su hora se estima con su marcador (leído antes y después de la línea) o se le asigna un cruce "sin dorsal" cercano. Esas horas salen con `*` y van a revisión. Con un grupo sintético de 4 personas pasó de 2–3 a 4 de 4 cuando los marcadores se alcanzan a ver; detalle en [docs/grupos.md](docs/grupos.md).

**Recomendación práctica:** que el marcador se lea **antes** de cruzar. Marcador grande, adelante y atrás, impreso en papel mate sin recortar el margen blanco; cámara mirando a la gente antes de la línea; línea lejos de los bordes de la imagen; `--leer-cada 1` (por defecto).

```powershell
python src/generar_marcadores.py --desde 0 --cantidad 4 --copias 2   # PDF A4 en marcadores/
python src/contador_personas.py --inscritos data/inscritos.csv
```

Detalle, recomendaciones de impresión y qué falta probar: [docs/dorsales.md](docs/dorsales.md).

## Pruebas

```powershell
python -m pytest
```

Las pruebas no necesitan webcam: usan trayectorias y videos sintéticos. La prueba completa con YOLO (`tests/test_contador_video.py`) se salta si no está `yolov8n.pt`. El generador de video permite ver el programa funcionando sin cámara:

```powershell
python tests/video_sintetico.py                                    # 4 personas, 3 cruces (2 entra, 1 sale)
python src/contador_personas.py --video video_sintetico.mp4        # entran 2; la salida de quien no entró se ignora
python tests/video_sintetico.py --ida-vuelta --salida video_ida_vuelta.mp4   # 1 persona entra y sale
python tests/video_sintetico.py --cerca --salida video_cerca.mp4   # personas cortadas abajo, como la webcam de un notebook
python src/contador_personas.py --video video_cerca.mp4 --tiempo-real
python tests/video_sintetico.py --marcadores --salida video_marcadores.mp4
python src/contador_personas.py --video video_marcadores.mp4       # filas con dorsal 7 y 25
python tests/video_sintetico.py --vuelve --salida video_vuelve.mp4   # el 7 sale de la imagen y vuelve tapado
python src/contador_personas.py --video video_vuelve.mp4           # 1 fila: dorsal 7 con entrada y salida
python tests/video_sintetico.py --grupo-frente --salida video_grupo.mp4      # 4 personas juntas, de frente
python src/contador_personas.py --video video_grupo.mp4 --linea 1,0.6,0,0.6   # 4 dorsales con hora (* = estimada)
```

## Resultados medidos

Solo se informa lo que se midió. Todo lo demás está marcado como pendiente.

| Qué | Resultado | Condiciones |
|---|---|---|
| Suite de pruebas | 79 OK en el notebook (versión del 11-12); 114 OK en la nube con E7, E8 y dorsal persistente (14-12) | pytest |
| Video sintético | 3/3 cruces, a velocidad normal y con `--tiempo-real`, persona cerca y lejos | Videos de `tests/video_sintetico.py` |
| Velocidad de detección | ~2,7 detecciones/s con `--tamano 320`; ~0,8 con 640 | Notebook con CPU Intel Pentium 5405U (2 núcleos), sin GPU |
| Prueba con webcam real | 6 cruces reales (3 entradas, 3 salidas), el sistema contó **5** | 2 personas, una en silla con ruedas moviéndose cerca de la línea; 09-12-2026 |

Después de la prueba con webcam se corrigió la causa del error (se contaba un solo cruce por id y el movimiento encima de la línea confundía el sentido): ahora cada cruce cuenta y existe la franja `--margen`. **Esa corrección se probó con video sintético, pero aún no se ha vuelto a medir con webcam.** La lectura de dorsales ArUco se probó con video sintético, **no con marcadores impresos frente a una cámara real**.

## Validación en terreno (E7)

Mientras el contador corre, otra persona marca cada cruce en el mismo PC (mismo reloj). Al terminar, un script compara ambas listas:

```powershell
# Terminal 1
python src/contador_personas.py --exportar
# Terminal 2: tecla e = entra, s = sale, z = deshacer, ESC = terminar
python src/conteo_manual.py --nota "puerta, prueba 1"
# Al cerrar ambos
python src/validar_conteo.py --programa reportes/reporte_<fecha>_cruces.csv --manual reportes/conteo_manual_<fecha>.csv
```

Entrega el error de conteo por sentido y en total y, emparejando por hora (`--tolerancia`, 2 s por defecto), los aciertos, los cruces perdidos y los contados de más, para ver errores que se compensan. Opciones: `--desfase`, `--desde`/`--hasta`, `--exportar`. Protocolo, ejemplo y tabla de resultados: [docs/validacion.md](docs/validacion.md).

**Estado:** herramientas probadas con datos sintéticos. La medición real en la puerta aún no se hace, así que el error del contador sigue sin medirse.

## Cronometraje de carreras (E8)

La cámara de meta corre el contador con `--exportar`; la hora del disparo se marca en el mismo PC con `conteo_manual.py` (tecla `d`) o se escribe a mano. `tiempos_carrera.py` calcula el tiempo de cada dorsal desde el disparo de su distancia, con la categoría sacada de la tabla de inscritos:

```powershell
python src/tiempos_carrera.py --meta reportes/reporte_<fecha>_cruces.csv --disparo-csv reportes/conteo_manual_<fecha>.csv --inscritos data/inscritos.csv
python src/tiempos_carrera.py --meta meta.csv --disparo "3K=10:00:00,6K=10:15:00" --inscritos data/inscritos.csv
python src/tiempos_carrera.py --meta meta.csv --salida salida_cruces.csv --disparo 10:00:00   # + tiempo neto con cámara de salida
```

- **Grupos:** si se sabe el orden de llegada pero falta la hora de alguien (iba tapado), se agrega su fila con la hora vacía y se **estima por interpolación** entre sus vecinos.
- **Revisión manual:** cruces sin dorsal, dorsales repetidos o no inscritos, llegadas antes del disparo y horas estimadas van a una lista aparte; se corrige el CSV en Excel y se vuelve a correr.
- **Salida:** `tiempos_<fecha>.csv`, `tiempos_<fecha>_revision.csv` y un PDF con la clasificación general y por categoría, en blanco y negro.

Otras opciones: `--desfase-salida`, `--sentido-meta`, `--sentido-salida`, `--sin-pdf`, `--nota`, `--carpeta`. Detalle: [docs/tiempos.md](docs/tiempos.md).

**Estado:** probado con datos y video sintéticos. No se ha probado con corredores reales y la precisión de los tiempos no está medida: con ~2–3 detecciones por segundo en el notebook, la hora de cruce no puede ser más fina que 0,3–0,5 s.

## Privacidad

- **No se guardan imágenes, video ni rostros.** Los cuadros se procesan en memoria y se descartan. No hay reconocimiento facial.
- Solo se registran horas de entrada y salida y, si se leyó, el número de dorsal. El id del seguidor es interno y no sale en los reportes.
- Los reportes (`reportes/`), los datos (`data/`, `*.csv`), los videos y los modelos están excluidos del repositorio por `.gitignore`.
- En Chile rige desde el 1 de diciembre de 2026 la Ley 21.719 de protección de datos personales. Un dorsal unido a una tabla de inscritos identifica a personas, así que antes de usar el sistema con público hay que avisar en el lugar (letrero), pedir autorización a los responsables del espacio y del evento, y definir quién guarda los resultados y por cuánto tiempo. Esto no es asesoría legal.

## Limitaciones y trabajo futuro

**Limitaciones conocidas**

- En CPU de notebook la detección es lenta (ver tabla). Si una persona avanza más de ~0,8 veces su altura entre dos detecciones, el seguidor puede darle un id nuevo.
- Sin marcador leído no hay forma de saber quién es: el cruce no crea fila, se cuenta como "sin dorsal" y va a revisión. No se usa la cara ni la ropa (en la carrera todos usan la misma polera).
- Personas en grupo apretado se tapan entre sí y pueden no contarse.
- `--confianza`, `--margen` y las constantes de `src/dorsales.py` son valores de partida, no calibrados.
- Los diccionarios ArUco de OpenCV llegan a 2.320 marcadores distintos (`DICT_APRILTAG_36h10`); una carrera de ~4.000 corredores necesita separar por distancia u otra estrategia.

**Trabajo futuro**

- Hacer la medición real de E7 en una puerta (al menos 30 cruces por sentido) y llenar la tabla de `docs/validacion.md`.
- Probar marcadores impresos: distancia máxima de lectura, desenfoque al correr, luz de sol.
- Probar E8 y los grupos con personas reales (los dorsales vistos sin cruce ya se estiman con su marcador, ver `docs/grupos.md`).
- Equipo más potente o GPU para la carrera; cámara alta en ángulo y, opcionalmente, una segunda cámara.
- Explorar la cámara estéreo Basler para separar personas en grupo por profundidad.
- Interfaz simple para la mesa de control (hora del disparo, resultados en vivo, revisión manual, exportar).

## Documentación

| Documento | Contenido |
|---|---|
| [docs/informe_entrega.md](docs/informe_entrega.md) | Informe de entrega: objetivos, etapas, decisiones técnicas y resultados |
| [docs/prueba_lab.md](docs/prueba_lab.md) | Guía para una prueba en terreno y problemas frecuentes |
| [docs/validacion.md](docs/validacion.md) | E7: protocolo de validación contra conteo manual |
| [docs/tiempos.md](docs/tiempos.md) | E8: tiempos de carrera desde el disparo, por dorsal |
| [docs/grupos.md](docs/grupos.md) | Grupos: hora de cruce estimada con el marcador cuando pasan varias personas juntas |
| [docs/dorsales.md](docs/dorsales.md) | Lectura de dorsales con ArUco |
| [docs/GUIA_E0.md](docs/GUIA_E0.md) | Preparación del repositorio y el entorno (E0) |

## Autor

Alonso Barra — estudiante de Ingeniería Civil Informática UBB.
