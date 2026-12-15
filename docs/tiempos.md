# E8: tiempos de carrera desde el disparo, por dorsal

Objetivo: con la cámara de **meta** (y opcionalmente una de **salida**), sacar la clasificación de cada distancia con el tiempo de cada corredor desde el disparo (*gun time*), su categoría y una **lista de revisión manual** para lo que la cámara no resolvió.

## Cómo funciona

1. En la meta corre `contador_personas.py --exportar` con la línea atravesando la meta: cada cruce queda en `reporte_<fecha>_cruces.csv` con su hora (reloj del PC) y el dorsal leído con ArUco (ver `docs/dorsales.md`).
2. La hora del **disparo** se anota en el mismo PC con `conteo_manual.py` (tecla `d`, con `--nota 3K` para decir de qué distancia es), o se escribe a mano con `--disparo`.
3. `tiempos_carrera.py` calcula **tiempo = hora de llegada − hora del disparo de su distancia**. La categoría y la distancia salen de la **tabla de inscritos** (no se leen de la imagen).
4. Con una cámara de **salida** (otro CSV de cruces, `--salida`) se calcula además el **tiempo neto** (desde que cada uno cruzó la salida).

### Reloj común

Todo se compara con horas del reloj del PC. Lo más seguro es que **un solo PC** registre el disparo y la meta (y la salida si está en el mismo lugar). Si salida y meta van en PCs distintos, sincronizar la hora de Windows por internet antes de la carrera (Configuración > Hora > Sincronizar ahora) y, si queda diferencia, corregirla con `--desfase-salida` (segundos que se suman a las horas de la salida).

### Grupos y revisión manual

El CSV de meta se puede **corregir en Excel y volver a correr** el script; nada se pierde.

| Caso | Qué hace el script | Cómo se arregla |
|---|---|---|
| Cruce con hora pero **sin dorsal** (no se leyó el marcador) | Va a la revisión con su hora | Escribir el dorsal en esa fila |
| Se sabe **quién llegó y en qué orden**, pero falta su cruce (iba tapado en un grupo) | Agregar una fila con el dorsal y la **hora vacía** en su lugar del orden: la hora se **estima** repartiendo parejo entre la fila anterior y la siguiente con hora | Queda "hora estimada" y en la revisión, para confirmar |
| **Dorsal repetido** (cruzó dos veces) | Vale la primera llegada | Revisar la otra |
| Dorsal **no inscrito**, o llegada **antes del disparo** | A revisión | Corregir el dorsal o la hora |
| Inscrito **sin llegada** | Se lista aparte | Ver si abandonó o no se leyó |

## Uso

```powershell
# disparo anotado en el mismo PC: python src/conteo_manual.py  (tecla d)
python src/tiempos_carrera.py --meta reportes/reporte_<fecha>_cruces.csv --disparo-csv reportes/conteo_manual_<fecha>.csv --inscritos data/inscritos.csv
# disparo escrito a mano, una sola distancia
python src/tiempos_carrera.py --meta meta.csv --disparo 10:00:00
# 3K y 6K con largadas distintas
python src/tiempos_carrera.py --meta meta.csv --disparo "3K=10:00:00,6K=10:15:00" --inscritos data/inscritos.csv
# con cámara de salida (tiempo neto)
python src/tiempos_carrera.py --meta meta.csv --salida salida_cruces.csv --disparo 10:00:00 --desfase-salida 0.4
```

Otras opciones: `--sentido-meta sale` (si en la cámara de meta la llegada sale como "sale"), `--sin-pdf`, `--nota "texto"` (encabezado del PDF), `--carpeta`.

Guarda en `reportes/`: `tiempos_<fecha>.csv` (distancia;posicion;dorsal;categoria;pos_categoria;hora_llegada;tiempo;tiempo_s;tiempo_neto;estado), `tiempos_<fecha>_revision.csv` y `tiempos_<fecha>.pdf` (tablas en blanco y negro, sin imágenes).

Tabla de inscritos: la misma de `docs/dorsales.md` (`marcador;dorsal;categoria;distancia`); este script usa `dorsal`, `categoria` y `distancia`. Plantilla vacía en `docs/plantillas/inscritos_plantilla.csv`. La tabla real va en `data/` y **no se sube** al repositorio.

## Ejemplo (ilustración referencial, datos sintéticos)

```
Disparo: 3K 10:00:00,000, 6K 10:05:00,000
=== Clasificacion 3K ===
 Pos  Dorsal Categoria    Pos.cat       Llegada      Tiempo  Estado
   1      25 M20-29             1  10:18:41,200   0:18:41,2  leido
   2       7 M20-29             2  10:19:05,900   0:19:05,9  leido
   3      12 F20-29             1  10:19:07,700   0:19:07,7  hora estimada
   4      31 F30-39             1  10:19:09,000   0:19:09,0  leido

=== Clasificacion 6K ===
 Pos  Dorsal Categoria    Pos.cat       Llegada      Tiempo  Estado
   1      40 M30-39             1  10:33:10,000   0:28:10,0  leido

Para revisar a mano: 3
  fila    4   10:19:06,400  dorsal ''  sin dorsal (escribirlo en el CSV de meta)
  fila    5   10:19:07,700  dorsal '12'  hora estimada
  fila    8   10:35:00,000  dorsal '7'  dorsal repetido (vale la primera llegada)
Inscritos sin llegada registrada: 1 (41)
```

## Qué está probado y qué no

- Probado (`pytest`): disparos por distancia (también con coma decimal), interpolación por orden entre vecinos, clasificación general y por categoría, todos los casos de revisión, tiempo neto con desfase, CSV y PDF; de punta a punta con YOLO sobre el video sintético con marcadores: la línea hace de meta y salen 7 primero y 25 segundo, con 0 filas para revisar.
- **No probado**: ninguna carrera ni prueba con personas reales, marcadores impresos a la velocidad de un corredor, dos PCs con relojes distintos, cientos de llegadas por minuto. **No se ha medido la precisión de los tiempos**: depende de los FPS de detección: con ~2–3 detecciones por segundo (notebook) pasan 0,3–0,5 s entre una y otra, así que la hora de cruce no puede ser más fina que eso. El error real está sin medir.

## Límites y pendientes conocidos

- Un corredor cuyo marcador se vio pero cuyo cruce no se registró (grupos) ahora aparece con hora **estimada** por su marcador (columna `metodo` del CSV de cruces; estado "hora estimada (...)"). Ver `docs/grupos.md`. Si el marcador no se vio nunca, hay que agregarlo a mano en el CSV (con la hora vacía para que se estime por orden).
- El disparo se marca a mano: la reacción de quien aprieta la tecla se suma a todos los tiempos de esa distancia (igual para todos).
- El notebook actual (~2–3 detecciones/s) no alcanza para una meta con grupos grandes: para la carrera hace falta un PC más potente. Medido en el notebook de desarrollo (Intel Pentium 5405U, sin GPU): ~2,7 detecciones/s a 320 px y ~0,8 a 640 px.
- Privacidad: solo dorsales y horas. Publicar resultados con nombres requiere la autorización de la organización (Ley 21.719).
