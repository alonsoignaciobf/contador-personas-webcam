# E7: validar el contador contra un conteo manual

Objetivo: medir cuánto se equivoca el contador en un lugar real (por ejemplo, la puerta de una sala), comparando sus cruces con lo que anota una persona en el mismo momento. El resultado es un **error medido**, no un valor supuesto.

## Herramientas

| Script | Qué hace |
|---|---|
| `src/contador_personas.py --exportar` | Además del CSV por persona, guarda `reporte_<fecha>_cruces.csv`: **todos** los cruces en orden (`n;fecha;hora;id;sentido;dorsal`), también las salidas que el registro por persona ignora. |
| `src/conteo_manual.py` | Conteo manual en la terminal con el **reloj del mismo PC**: `e` = entra, `s` = sale, `z` = deshacer, ESC o `q` = terminar. Guarda `reportes/conteo_manual_<fecha>.csv` al tiro en cada marca. |
| `src/validar_conteo.py` | Compara los dos CSV y reporta el error por sentido y en total. |
| `docs/plantillas/conteo_manual_plantilla.csv` | Plantilla vacía (`n;fecha;hora;sentido;nota`) para anotar a mano en Excel si no se usa `conteo_manual.py`. |

## Protocolo (puerta de una sala)

1. **Permiso y aviso** como en `docs/prueba_lab.md` (no se graban imágenes ni video).
2. Ubicar la cámara y la línea (ver `docs/prueba_lab.md`). Cruzar una vez para revisar que el sentido sale bien.
3. Abrir **dos terminales** en la carpeta del proyecto, con el entorno activado (`.\.venv\Scripts\Activate.ps1`):
   ```powershell
   # Terminal 1: el contador
   python src/contador_personas.py --exportar
   # Terminal 2: quien cuenta a mano aprieta e / s en cada cruce
   python src/conteo_manual.py --nota "puerta, prueba 1"
   ```
   Así las dos listas tienen el mismo reloj. Quien cuenta mira la puerta, no la pantalla, y marca cuando la persona **cruza la línea** (no cuando aparece).
4. Duración sugerida: 20 a 30 minutos o al menos 30 cruces por sentido (con pocos cruces un error porcentual dice poco).
5. Cerrar el contador con ESC y el conteo manual con ESC.
6. Validar:
   ```powershell
   python src/validar_conteo.py --programa reportes/reporte_<fecha>_cruces.csv --manual reportes/conteo_manual_<fecha>.csv --exportar reportes/validacion_prueba1.csv
   ```
   Opciones: `--tolerancia 3` (segundos para emparejar, por defecto 2), `--desfase -1.5` (si el manual se anotó con otro reloj: segundos a sumarle), `--desde 10:00:00 --hasta 10:30:00` (comparar solo una ventana, por ejemplo si el contador partió antes).
7. Repetir en otras condiciones (más gente, otra hora, otra luz) y anotar cada prueba en la tabla de abajo.

## Qué significa cada número

- **Error de conteo** = (programa − manual) / manual × 100 %, por sentido y en total. Si el manual no tiene horas (columna `hora` vacía), solo se calcula esto.
- Con horas, cada cruce manual se **empareja** con uno del programa del mismo sentido, a no más de `--tolerancia` segundos y respetando el orden en el tiempo (se busca la mayor cantidad de parejas). Así se ven los errores que se compensan (uno perdido + uno de más = diferencia 0):
  - **Aciertos**: en ambos. **Perdidos**: solo en el manual. **De más**: solo en el programa.
  - **Sensibilidad** = aciertos / manual (cuántos cruces reales vio). **Precisión** = aciertos / programa (cuántos de los que contó eran reales).
- La lista "Cruces para revisar" y el CSV de `--exportar` dicen la hora de cada error, para ver qué pasó (grupo, alguien parado en la línea, etc.).

La tolerancia de 2 s es un valor de partida, **no medido**: suma la reacción de quien cuenta y el retraso de la detección (en el notebook, ~2–3 detecciones por segundo). Si casi todos los errores son pares "perdido + de más" separados por 2–4 s, subir la tolerancia.

## Ejemplo (ilustración referencial, datos sintéticos)

```
=== Validacion contra conteo manual ===
Sentido   Manual  Programa   Dif.     Error
entra          5         6     +1   +20,0 %
sale           1         0     -1  -100,0 %
total          6         6     +0    +0,0 %

Emparejado por hora (tolerancia 2 s):
Sentido  Aciertos  Perdidos  De mas   Sensib.  Precision
entra           4         1       2    80,0 %     66,7 %
sale            0         1       0     0,0 %          -
total           4         2       2    66,7 %     66,7 %
```

El total da 0 % de error pero hubo 2 perdidos y 2 de más: por eso se reporta también el emparejado.

## Resultados medidos (llenar en la prueba)

| Prueba | Fecha y hora | Lugar / condiciones | Cruces manual (entra / sale) | Error entra | Error sale | Sensibilidad total | Precisión total |
|---|---|---|---|---|---|---|---|
| 1 | *pendiente* | | | | | | |
| 2 | *pendiente* | | | | | | |

**Estado al 14-12-2026:** las herramientas están probadas solo con datos y video sintéticos (ver abajo). **Todavía no hay ninguna medición real**: hasta llenar esta tabla, el error del contador es desconocido.

## Qué está probado y qué no

- Probado (pruebas automáticas, `pytest`): lectura de CSV con coma o punto decimal; conteo manual con teclas simuladas (marcar, deshacer, terminar); emparejado (errores que se compensan, mayor cantidad de parejas, desfase, ventana de horas, manual sin horas); de punta a punta con YOLO sobre el video sintético: el CSV de cruces trae los 3 cruces con su dorsal y la validación contra un conteo de totales da 0 % de error.
- **No probado**: una prueba real en la puerta, `conteo_manual.py` con el teclado real en Windows (usa `msvcrt`; en la nube se probó por entrada estándar), dos programas abiertos a la vez en el notebook (el conteo manual casi no usa CPU, pero no se midió).
