# Dorsales con marcador ArUco

Objetivo: que cada cruce de la línea quede con el **número de dorsal** de la persona, también cuando pasan varias juntas o alguien queda tapado justo al cruzar.

## Cómo funciona

1. Después de cada detección de YOLO se busca el marcador **solo dentro de la caja de cada persona** (no en toda la imagen). Si la caja es chica, el recorte se agranda antes de buscar.
2. Si dos cajas se superponen (grupo apretado) y el marcador cae en ambas, queda con la persona cuyo centro está más cerca del marcador.
3. Cada lectura es un **voto** para el id del seguidor. El dorsal de la persona es el más votado (marcador de adelante y de atrás cuentan igual porque llevan el mismo número).
4. Al cruzar, el cruce lleva el dorsal votado **hasta ese momento** (provisorio). Con dorsal, la salida se une con la entrada de la misma persona aunque el seguidor le haya cambiado el id. Al cerrar, cada fila se recalcula con **todas** las lecturas (también las de después de cruzar) y se imprime una **lista para revisar a mano**: filas sin dorsal o con lecturas de otro marcador.

No hay reconocimiento facial y no se guardan imágenes: solo se leen los cuadros negros y blancos del marcador.

## El dorsal no se pierde (aunque cambie el id)

El **dorsal** es lo que identifica a la persona; el id del seguidor es solo un número interno que puede cambiar. Por eso:

| Situación | Qué hace el programa |
|---|---|
| Queda **tapada a mitad de la imagen** (grupo) y reaparece con id nuevo | El id nuevo **hereda** el dorsal si aparece cerca de donde se perdió (hasta ~15 detecciones después) y hay **un solo** candidato. Si después se lee su marcador, manda la lectura. Queda en la revisión como "dorsal heredado" si nunca se confirmó. |
| **Sale de la imagen** y vuelve | No hereda nada al volver (podría ser otra persona). Se le **vuelve a leer** el marcador, y apenas se lee, sus cruces pasan a su fila (la terminal avisa "reconocido de nuevo"), aunque haya cruzado antes de la lectura. |
| El mismo dorsal entra y sale varias veces | **Una sola fila por dorsal**: primera entrada y última salida. |
| **Nunca** se leyó su marcador | No hay forma de saber su dorsal: el cruce **no crea fila**; se cuenta aparte ("cruces sin dorsal") y va a la lista de revisión con su hora. |

No se usa la cara (prohibido en este proyecto y dato sensible) ni la ropa (en la carrera todos usan la misma polera): **solo el marcador**. Para que no se pierda, lo importante es que el marcador **se lea antes de cruzar**: marcador grande, adelante y atrás, cámara antes de la línea y `--leer-cada 1` (por defecto).

La terminal, la ventana, el panel, el CSV (`n;dorsal;fecha;hora_entrada;hora_salida;demora_s`) y el PDF muestran **solo el dorsal**: el id es interno y no se muestra. Cuando alguien vuelve y se le lee el marcador, la terminal avisa `dorsal 7  reconocido de nuevo: entra ... sale ...`.

## Prueba con marcadores impresos

```powershell
python src/generar_marcadores.py --desde 0 --cantidad 4 --copias 2    # PDF en marcadores/
python src/contador_personas.py --exportar                             # el CSV trae la columna dorsal
```

- Imprimir al 100 % en papel blanco mate (sin mica: el brillo impide leerlo) y **no recortar el margen blanco**.
- Pegarlo en el pecho y (la segunda copia) en la espalda.
- Opciones útiles: `--leer-cada 2` (busca marcadores cada 2 detecciones si el PC va lento), `--sin-dorsales` (apaga la lectura), `--inscritos data/inscritos.csv` (traduce marcador a dorsal).

Tabla de inscritos (ilustración referencial, `;` y utf-8-sig, en `data/`, que no se sube al repositorio):

```
marcador;dorsal;categoria;distancia
0;1001;Varones 20-29;6K
1;2001;Damas 20-29;3K
```

## Qué está probado y qué no

- Probado con **video sintético** (`python tests/video_sintetico.py --marcadores`): personas con marcador que se **tapa cerca de la línea**; las filas quedan con su dorsal correcto (7 y 25; el 12 solo sale y se ignora) en el CSV, a velocidad normal, con `--tiempo-real` y con `--cerca`. Con `--ida-vuelta` la persona 7 queda en una fila con entrada, salida y demora. Al comienzo del video dos personas caminan superpuestas y el cruce de una sale con el dorsal provisorio equivocado (3); al cerrar se corrige a 7 y queda en la lista de revisión. Una lectura falsa aislada (marcador 190, 1 vez contra 32) no cambia el dorsal gracias a la votación.
- Probado que el PDF generado se vuelve a leer con la cámara "perfecta" (render del PDF).
- Leer marcadores de 5 personas tarda ~6 ms en el PC de la nube (no medido en el notebook).
- Probado con video sintético `--vuelve`: la persona 7 entra, sale de la imagen, vuelve con id nuevo y cruza con el marcador tapado; queda 1 fila con dorsal 7, entrada y salida. Herencia a mitad de imagen probada con datos sintéticos (también que no adivina con 2 candidatos o si salió por el borde).
- **No probado**: marcadores impresos frente a la webcam real, distancia máxima de lectura, movimiento rápido (desenfoque), luz de sol, papel arrugado, cámara alta en ángulo, y grupos grandes. Los valores de las constantes de `src/dorsales.py` son de partida.

## Para la carrera (~4.000 corredores)

El diccionario por defecto es `DICT_5X5_1000` (1.000 marcadores, del 0 al 999). Sus celdas son más chicas que las de un 4x4, así que conviene imprimirlo grande (10 cm o más); la distancia de lectura no está medida. Para volver al anterior: `--diccionario DICT_4X4_250` (en el contador y en `generar_marcadores.py`, siempre el mismo en los dos). Ningún diccionario de OpenCV llega a 4.000 (el más grande, `DICT_APRILTAG_36h10`, tiene 2.320). Opciones a decidir más adelante: un diccionario por distancia (3K y 6K) si salen a distinta hora, o la tabla de inscritos con el número también impreso para la revisión manual.
