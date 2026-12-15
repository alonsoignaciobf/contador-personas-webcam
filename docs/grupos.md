# Grupos: tomar el tiempo cuando pasan varias personas juntas

## El problema

Cuando un grupo cruza apretado, YOLO junta o pierde personas, el seguidor les cambia el id y el cruce de alguien no se registra, o queda "sin dorsal". Con el video sintético de 4 personas juntas (todas con marcador), la versión anterior registraba **2 o 3 de 4**.

## Qué se agregó

1. **Búsqueda del marcador en toda la imagen**, además de dentro de la caja de cada persona. Si YOLO no ve a alguien, su marcador igual puede leerse.
2. **Cruce por marcador** (`src/cruces_marcador.py`). Cada lectura del marcador queda como un avistamiento: dorsal, hora y distancia a la línea.
   - Si el dorsal se vio a un lado de la línea y después al otro, la hora de cruce se **estima interpolando** el momento en que pasó por la línea (método `marcador`).
   - Si solo se vio acercándose y desapareció cerca de la línea: si hay un cruce **sin dorsal** registrado a pocos segundos, ese cruce toma el dorsal y conserva su hora de cámara (método `orden`); si no, la hora se extrapola con su velocidad (método `extrapolado`). En vivo solo se extrapola a quien ya lleva 2 s sin verse, para no anunciar un cruce que la cámara todavía puede ver; al cerrar se extrapola a todos.
   - Un cruce registrado por la cámara con ese dorsal **siempre manda**: lo estimado solo se agrega si ese dorsal no tiene cruce en ese sentido a menos de 4 s.
3. Todo lo estimado queda **marcado**: `*` junto a la hora en la terminal y el PDF, columnas `metodo_entrada`/`metodo_salida` en el CSV por dorsal, columna `metodo` en el CSV de cruces, y estado "hora estimada (...)" en `tiempos_carrera.py`. También va a la **lista de revisión**.

`--solo-cajas` apaga la búsqueda en toda la imagen (más liviano para el PC).

## Resultados con video sintético (ilustración referencial: no son personas reales)

| Video | Antes | Ahora |
|---|---|---|
| Grupo **de frente** a la cámara (`--grupo-frente`, línea horizontal) | 2 de 4 | **4 de 4** (2 marcadas con `*`) |
| Grupo de lado, 70 px entre personas (`--grupo --separacion 70`) | 3 de 4 | **4 de 4** (1 asignado por orden) |
| Grupo de lado, 55 px (`--grupo --separacion 55`) | 3 de 4 | 3 de 4 |
| Grupo de lado, 40 px (`--grupo --separacion 40`) | 1 de 4 | 1 de 4 |

En los dos últimos casos el marcador de los que faltan **no se ve nunca** en el video (lo tapa la persona de al lado). Sin ver el marcador no hay forma de saber quién es: el cruce queda "sin dorsal" en la lista de revisión, con su hora, para identificarlo a mano.

```powershell
python tests/video_sintetico.py --grupo-frente --salida video_grupo.mp4
python src/contador_personas.py --video video_grupo.mp4 --linea 1,0.6,0,0.6
```

## Conclusión para la carrera

- La cámara debe mirar a los corredores **de frente** (que lleguen hacia ella), alta y en ángulo, con la línea **horizontal**: así los marcadores del pecho no se tapan entre sí aunque vengan lado a lado. De lado, quien va adelante tapa al de atrás.
- Marcador **adelante y atrás**, grande.
- Revisar siempre las horas con `*` y los cruces "sin dorsal".

## Qué no está probado

Nada de esto se probó con personas reales ni con marcadores impresos en movimiento. Los valores (4 s para unir, 25 % del ancho para "se acercaba", 3 s máximo para extrapolar, 2 s sin verse para extrapolar en vivo) son de partida, **no medidos**. No se midió cuánto más lento queda el notebook buscando en toda la imagen; si va lento, usar `--solo-cajas`.
