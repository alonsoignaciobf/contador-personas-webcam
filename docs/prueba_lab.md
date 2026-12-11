# Guía de prueba en terreno (puerta de una sala)

Cómo usar el contador para contar cuántas personas pasan por una puerta y a qué hora, y cómo validar el resultado contra un conteo manual (etapa E7).

## 1. Antes de la prueba

- **Permiso y aviso.** Pide autorización al profesor o encargado del lugar y pon un aviso visible en la puerta, por ejemplo: *"Se está probando un contador automático de personas. No se graban imágenes ni video; solo se registran horas y cantidades."* No somos abogados: si hay dudas sobre permisos o datos personales, que las resuelva el responsable del lugar.
- **Energía.** Conecta el notebook al cargador y desactiva la suspensión mientras dure la prueba. El reporte se guarda al cerrar el programa: si el equipo se apaga de golpe, se pierden los datos de esa sesión.

## 2. Ubicar la cámara

- Que la cámara vea a las personas **de cuerpo entero o casi** al pasar por la puerta, desde un costado o en diagonal, y sin contraluz (no apuntar a una ventana).
- Las personas deben **atravesar** la línea en la imagen. Si en la imagen caminan de lado a lado, usa una línea vertical (la que viene por defecto). Si caminan hacia la cámara o alejándose, usa una línea horizontal.

## 3. Ejecutar

Desde la carpeta del proyecto, en la terminal de VS Code (PowerShell):

```powershell
.\.venv\Scripts\Activate.ps1
python src/contador_personas.py
```

Ejemplos de opciones:

```powershell
python src/contador_personas.py --linea 0,0.6,1,0.6       # línea horizontal al 60 % del alto
python src/contador_personas.py --sentidos sale,entra     # invierte cuál lado es la entrada
python src/contador_personas.py --exportar                # además guarda un CSV para Excel
python src/contador_personas.py --tamano 416              # detecta mejor de lejos, pero más lento
```

La flecha dibujada en la línea apunta hacia el primer sentido (`entra` por defecto). **Antes de empezar, cruza tú mismo una vez** y revisa que el panel sume en "Entraron" (no en "Salieron"); si sale al revés, reinicia con `--sentidos sale,entra`.

Para terminar: **ESC** en la ventana (o cerrar la ventana, o Ctrl+C en la terminal). Se imprime el resumen y se guarda el PDF en `reportes/` (con `--exportar`, también el CSV). La carpeta `reportes/` no se sube a GitHub.

## 4. Validar contra un conteo manual (E7)

1. Mientras corre el programa, otra persona anota a mano a cada persona que entra y su hora, y la hora en que sale (con un cronómetro o en papel).
2. Al cerrar, compara con la tabla "Entradas y salidas por persona" del PDF.
3. Anota los resultados:

| | Manual | Sistema |
|---|---|---|
| Entraron | | |
| Salieron | | |
| Demora de cada persona (s) | | |

Error de conteo: `|sistema − manual| / manual × 100 %`; error de demora: diferencia en segundos por persona. Reporta el error medido tal cual, junto con las condiciones (luz, ubicación de la cámara, si pasaban en grupo). Los valores de `--confianza` y la ubicación de la línea son puntos de partida, no están calibrados: ajústalos según lo que midas.

## 5. Problemas frecuentes

| Problema | Qué hacer |
|---|---|
| "FPS deteccion" muy bajo | El video se ve fluido igual, y el conteo aguanta detecciones lentas mientras la persona no avance más de ~0,8 veces su altura entre dos detecciones. Conecta el cargador (en batería Windows baja la velocidad), cierra otros programas y pon la cámara más lejos para que la persona tarde más en cruzar. Si aún es bajo, prueba `--tamano 256`. |
| No cuenta nada | Espera a que la terminal diga "Modelo listo" y "Contando desde las ...": la primera detección tarda unos segundos y antes de eso no se cuenta a nadie. La persona tiene que **atravesar** la línea: con la línea vertical (por defecto) hay que pasar de un lado al otro de la imagen, no acercarse o alejarse de la cámara (para eso usa `--linea 0,0.6,1,0.6`). Fíjate que el número `id` sobre la persona no cambie mientras camina; si cambia a cada rato, avísame con lo que ves. |
| Cuenta de más | Quien se mueve encima de la línea (por ejemplo, sentado en una silla con ruedas) puede sumar cruces. Hay una franja de tolerancia a cada lado de la línea; si igual cuenta de más, ensánchala con `--margen 0.08`. Para la prueba, deja la línea donde la gente pasa caminando, no donde se queda quieta, y lejos de los bordes de la imagen. |
| El id cambia aunque sea la misma persona | Pasa si sale de la imagen y vuelve, o si otra persona la tapa: el programa no reconoce caras. Entrada y salida se unen por el id (más adelante, por el dorsal), así que si el id cambia, la salida se ignora (la terminal dice "ignorado: sin entrada previa") y la entrada queda "sin salida". Para la prueba, deja que la persona se mantenga visible entre la entrada y la salida. |
| Cuenta de menos | Personas en grupo se tapan entre sí. Pon la cámara más alta o más de lado. Baja `--confianza` (ej. 0.3) si no detecta personas lejanas. |
| No abre la cámara | Revisa Configuración > Privacidad > Cámara en Windows, o prueba `--camara 1`. |
| La ventana no responde a ESC | Haz clic en la ventana antes de presionar ESC. |
