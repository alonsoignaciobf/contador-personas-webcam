# Informe de entrega: contador de personas con webcam

Práctica Profesional I, Ingeniería Civil Informática. Diciembre de 2026.

## 1. Contexto y objetivo

**Objetivo final.** Un prototipo para la Gran Corrida UBB (3 km y 6 km) que detecte a los corredores y mida el tiempo de cada uno desde la partida hasta la meta usando solo cámaras, sin chips. La tecnología de captura no está cerrada: webcams, marcadores ArUco o la cámara estéreo Basler disponible siguen siendo opciones, y el diseño no las excluye.

**Objetivo de esta entrega.** Un primer sistema, más simple, que sirva de base: con una webcam, detectar personas, seguirlas con un id, registrar cuándo cruzan una línea virtual y en qué sentido, y entregar un reporte. Plan de pruebas: primero la entrada de una sala, luego un casino en cierto horario y, si funciona, la oficina de deportes.

**Requisitos de trabajo.** Pasos chicos y verificables (un programa por etapa que corre solo), un archivo por tema con constantes al inicio, `argparse`, salida con ESC, CSV para Excel en español, pruebas con datos sintéticos antes de cada entrega y sin guardar imágenes ni rostros.

## 2. Etapas y estado

| Etapa | Qué pedía | Estado | Evidencia |
|---|---|---|---|
| E0 | Repositorio, entorno virtual, requirements, README, primer commit | Terminada | Tag `e0`; `src/verificar_entorno.py` (TODO OK en el notebook, cámara probada) |
| E1 | Abrir webcam, mostrar FPS, salir con ESC | Terminada | `src/e1_camara_fps.py`, tag `v0.1-etapa1` |
| E2 | Detectar personas (cajas y confianza) | Terminada | `src/e2_detectar_personas.py`, tag `v0.2-etapa2` |
| E3 | Seguimiento con id | Terminada | `src/e3_seguimiento.py`, `src/reasociar.py`, tag `v0.3-etapa3` |
| E4 | Línea virtual con conteo y dirección, sin duplicados | Terminada (corregida el 09-12) | `src/linea.py`, `src/e4_linea_conteo.py`, `tests/test_linea.py` |
| E5 | Registro con hora en memoria y panel en pantalla | Terminada (rediseñada el 11-12) | `src/registro.py`, `src/e5_registro_panel.py` |
| E6 | Resumen al cerrar y CSV opcional | Terminada, con reporte PDF | `src/contador_personas.py`, `src/reporte_pdf.py`, tag `v0.6-etapa6` |
| E7 | Validar contra un conteo manual, reportando el error | **Herramientas listas, falta medir** | `src/conteo_manual.py`, `src/validar_conteo.py`, [validacion.md](validacion.md). Una prueba preliminar el 09-12 (sección 4); la validación formal no se ha hecho |
| E8 | Dos líneas con reloj común, identificar corredores, exterior | **Implementada, sin prueba real** | Dorsales ArUco persistentes aunque cambie el id (`src/dorsales.py`), tiempos desde el disparo con salida opcional (`src/tiempos_carrera.py`), [tiempos.md](tiempos.md). No probada en exterior ni con corredores |

### Cambios de alcance durante la práctica

- **Del conteo de cruces al registro por persona (11-12).** La primera versión guardaba cada cruce (id, línea, dirección, hora). Para acercarse al cronometraje se cambió a una fila por persona: hora de entrada, hora de salida y demora. Una salida sin entrada previa se ignora. Se quitaron del reporte el resumen por intervalos y por línea, y las tablas del PDF quedaron en blanco y negro.
- **Lectura de dorsales adelantada desde E8 (11-12).** Con el registro por persona, unir la entrada con la salida por id falla si el id cambia. Un marcador en el dorsal resuelve eso, así que se implementó antes de E7.
- **E7 con herramientas en vez de una planilla (14-12).** Comparar solo totales esconde errores que se compensan (un cruce perdido y uno de más dan 0 %). Por eso el conteo manual se marca en el mismo PC con su hora y el validador empareja cruce por cruce.
- **El dorsal como identidad principal (14-12).** El id del seguidor cambia cuando alguien queda tapado o sale de la imagen. Ahora el dorsal manda: un id nuevo hereda el dorsal si se perdió a mitad de imagen con un solo candidato cerca, y al cerrar las filas se rehacen con el dorsal final, así entrada y salida del mismo dorsal quedan juntas. El id quedó como un número interno del seguidor: la terminal, la ventana, el panel, el CSV y el PDF muestran solo el dorsal. A pedido del usuario, el registro quedó con **una fila por dorsal** (primera entrada y última salida); un cruce sin marcador leído no crea fila, solo se cuenta aparte y va a revisión.
- **Grupos: hora de cruce por marcador (15-12).** En un grupo apretado YOLO pierde personas y su cruce no se registra. Se agregó la búsqueda del marcador en toda la imagen y la estimación de la hora de cruce con las lecturas del marcador antes y después de la línea (o la asignación a un cruce "sin dorsal" cercano). Lo estimado se marca con `*` y va a revisión. Si el marcador nunca se ve, no hay forma de saber quién es (ver `docs/grupos.md`).
- **E8 como cálculo posterior (14-12).** En vez de un programa con dos líneas en vivo, cada cámara (salida, meta) guarda su CSV de cruces y `tiempos_carrera.py` calcula después. Así una corrección manual en Excel se vuelve a procesar sin perder nada.

## 3. Decisiones técnicas

| Decisión | Alternativas | Por qué |
|---|---|---|
| YOLOv8n de Ultralytics, clase "person" | Modelos más grandes, HOG de OpenCV | Es el más liviano y corre en CPU; detección mucho más robusta que HOG. |
| Imagen de 320 px para el modelo por defecto | 640 px | En el notebook de desarrollo 640 px daba ~0,8 detecciones/s, 320 px ~2,7. Se pierde alcance para personas lejanas (`--tamano` lo ajusta). |
| Detección en un hilo aparte | Todo en un solo ciclo | La ventana se ve fluida y la detección siempre trabaja con el cuadro más reciente. |
| Seguidor propio "simple" por defecto | ByteTrack (propuesto al inicio) | Con 1 a 3 detecciones por segundo, ByteTrack perdía los ids. El seguidor simple une por cercanía, velocidad y bordes de la imagen. ByteTrack queda disponible con `--seguidor bytetrack`. |
| Cruce por cambio de lado del centro, con franja de tolerancia | Contar una vez por id | La prueba con webcam mostró que contar una vez por id pierde a quien entra y sale, y que el movimiento encima de la línea confunde el sentido. Ahora cada cruce cuenta y solo se confirma al salir de la franja (`--margen`). |
| Precargar el modelo antes de contar | Cargar en la primera detección | La primera detección tardaba 6 a 12 s en el notebook y se perdían cruces al inicio. |
| Marcadores ArUco para el dorsal | OCR del número, reconocimiento facial | ArUco viene en OpenCV, es rápido y tolera errores por diseño. OCR queda como respaldo. El reconocimiento facial se descartó por privacidad. |
| Leer el marcador solo dentro de la caja de cada persona y votar por id | Buscar en toda la imagen | Asocia cada marcador a una persona, funciona aunque el marcador se tape justo al cruzar y una lectura falsa aislada no cambia el resultado. |
| Re-identificar solo por marcador (herencia con un único candidato, nueva lectura al volver) | Re-identificación por cara o por ropa | La cara está descartada por privacidad y en la carrera todos usan la misma polera. Si hay dos candidatos no se adivina: va a revisión. |
| Diccionario `DICT_5X5_1000` (desde el 14-12; antes `DICT_4X4_250`) | `DICT_4X4_250`, `DICT_APRILTAG_36h10` (2.320 marcadores) | 1.000 marcadores dan margen para pruebas con más gente que los 250 del 4x4. Sus celdas son más chicas, así que hay que imprimirlo grande (10 cm o más); la distancia de lectura no está medida. La carrera (~4.000 corredores) supera cualquier diccionario de OpenCV: decisión pendiente (ver sección 6). |
| Solo datos en memoria; PDF y CSV al cerrar | Base de datos | Lo pide el alcance de la etapa y minimiza datos personales. |
| Conteo manual con el reloj del mismo PC | Cronómetro o papel | Ambas listas comparten reloj, así se pueden emparejar cruce por cruce con una tolerancia (2 s por defecto, no medida). |
| Tiempo desde el disparo (*gun time*), categoría desde inscritos | Leer la categoría de la imagen | El disparo es una sola hora por distancia; la categoría ya está en la inscripción y leerla de la imagen sumaría errores. |
| Interpolación por orden en grupos + lista de revisión | Embudo (*chute*) después de la meta | No se espera que la organización arme un embudo. Con el orden de llegada, la hora de quien iba tapado se estima entre sus vecinos y queda marcada para revisar. |

## 4. Resultados

### Medidos

| Qué | Resultado | Condiciones |
|---|---|---|
| Pruebas automáticas (pytest) | 79 OK en el notebook (versión del 11-12); 114 OK en la nube con E7, E8 y dorsal persistente | 11-12 y 14-12-2026 |
| Video sintético, conteo | 3 de 3 cruces esperados, a velocidad normal y simulando la webcam (`--tiempo-real`), con personas lejos y cerca de la cámara | `tests/video_sintetico.py` |
| Video sintético, dorsales | Filas con dorsal 7 y 25 correctos; un dorsal provisorio equivocado al cruzar en grupo se corrige al cerrar y queda en la lista de revisión | `tests/video_sintetico.py --marcadores` |
| Video sintético, dorsal persistente | La persona 7 sale de la imagen, vuelve con id interno nuevo y cruza tapada: queda 1 fila con dorsal 7, entrada y salida | `tests/video_sintetico.py --vuelve` |
| Video sintético, E7 | El CSV de cruces trae los 3 cruces con su dorsal; validación contra un conteo de totales: 0 % de error | Prueba de punta a punta con YOLO |
| Video sintético, E8 | Con la línea como meta: llegan 7 y luego 25, 0 filas para revisar | Prueba de punta a punta con YOLO |
| Video sintético, grupo de 4 | De frente: antes 2 de 4, ahora 4 de 4 (2 marcadas con `*`). De lado con 70 px entre personas: 3 → 4 de 4. Con 55 y 40 px sigue igual (3 y 1 de 4): esos marcadores nunca se ven | `tests/video_sintetico.py --grupo-frente` / `--grupo` |
| Velocidad de detección | ~2,7 detecciones/s a 320 px; ~0,8 a 640 px | CPU Intel Pentium 5405U (2 núcleos, 4 hilos), sin GPU |
| Webcam real (09-12-2026) | 6 cruces reales (3 entradas, 3 salidas); el sistema contó 5, con ids 1 a 7 | 2 personas en una sala, una sentada en una silla con ruedas moviéndose cerca de la línea; webcam integrada del notebook |

Error de la prueba con webcam: |5 − 6| / 6 = 17 % en el conteo de cruces. Es una sola prueba corta, no una validación. La causa se identificó (un cruce por id y temblor sobre la línea) y se corrigió con el conteo de cada cruce y la franja de tolerancia.

### No medido todavía

- El conteo con webcam real **después** de la corrección del 09-12 (la validación E7 con `validar_conteo.py`).
- `conteo_manual.py` con el teclado real en Windows y dos programas abiertos a la vez en el notebook.
- La precisión de los tiempos de carrera: con ~2–3 detecciones por segundo, la hora de cruce no puede ser más fina que 0,3–0,5 s.
- La exactitud de la hora de entrada y salida contra un cronómetro manual.
- La lectura de marcadores impresos frente a una cámara real: distancia máxima, desenfoque al correr, luz de sol, papel arrugado.
- El comportamiento con grupos grandes y en exterior.
- La velocidad en un equipo más potente o con GPU.

Los valores de `--confianza` (0,4), `--margen` (0,05) y las constantes de `src/dorsales.py` son puntos de partida, no calibrados.

## 5. Privacidad y aspectos a consultar

- El sistema no guarda imágenes, video ni rostros y no hace reconocimiento facial. Solo registra horas de entrada y salida y, si se leyó, el número de dorsal.
- Desde el 1 de diciembre de 2026 rige en Chile la Ley 21.719 de protección de datos personales. Un dorsal unido a la lista de inscritos identifica a personas, así que en la carrera los resultados son datos personales.
- Conviene consultar con el profesor guía y la oficina de deportes: autorización para instalar cámaras en el lugar, aviso visible a las personas, aviso en la inscripción de la carrera de que se usarán cámaras para el cronometraje, quién guarda los resultados y por cuánto tiempo. Este informe no es asesoría legal.

## 6. Camino a la carrera (trabajo futuro)

1. **Medir (E7)**: correr el protocolo de [validacion.md](validacion.md) en una puerta, con al menos 30 cruces por sentido, y reportar el error medido.
2. **Probar tiempos (E8)**: una carrera de prueba con 20 a 50 personas con marcador; medir la diferencia contra un cronómetro manual. Pendiente en el código: anotar los dorsales vistos sin cruce registrado.
3. **Marcadores reales**: imprimir y medir la distancia de lectura con 20 a 50 personas. Recomendación de montaje: marcador grande adelante y atrás, cámara alta en ángulo mirando a la gente antes de la línea (para leer el marcador antes de cruzar), línea lejos de los bordes de la imagen, y una segunda cámara si hace falta.
4. **Escala**: ~4.000 corredores superan los 2.320 marcadores del diccionario más grande de OpenCV. Opciones: un diccionario por distancia (3K y 6K) si parten a distinta hora, o número impreso junto al marcador para la revisión manual.
5. **Hardware**: un equipo con más CPU o GPU; la cámara estéreo Basler para separar personas en grupo por profundidad.
6. **Interfaz**: una aplicación local simple para la mesa de control (hora del disparo, vista en vivo, revisión manual, exportar resultados).

## 7. Cómo reproducir

Instalación, uso y pruebas están en el [README](../README.md). Para una prueba en terreno, ver [prueba_lab.md](prueba_lab.md) y [validacion.md](validacion.md); para dorsales, [dorsales.md](dorsales.md); para tiempos de carrera, [tiempos.md](tiempos.md).
