# Contador de personas con webcam

Sistema de visión por computador que **cuenta cuántas personas cruzan una línea virtual** y **en qué horario lo hacen**, usando solo una webcam común.

Es la base de un objetivo mayor: **cronometrar corredores en carreras de 3 y 6 km** usando webcams en la partida y en la meta, sin chips ni hardware especial.

> Estado: 🚧 en desarrollo (etapa E0: configuración del repositorio y del entorno).

## Cómo funciona (planificado)

1. **Detección**: YOLOv8n (modelo liviano, corre en CPU) encuentra personas en cada cuadro.
2. **Seguimiento**: ByteTrack asigna un ID a cada persona entre cuadros.
3. **Conteo**: cuando un ID cruza la línea virtual, se registra el cruce con su hora.
4. **Registro**: los cruces se guardan en CSV para analizarlos después.

## Privacidad

- El sistema **no guarda imágenes, video ni rostros**: solo procesa los cuadros en memoria.
- Solo se registran datos agregados (hora del cruce, sentido, conteo).
- Los datos generados (`data/`, `*.csv`) y los videos están excluidos del repositorio.

## Tecnologías

- Python 3.12
- OpenCV
- Ultralytics (YOLOv8 + ByteTrack)
- PyTorch (CPU)

## Estructura

```
├── src/        código fuente
├── tests/      pruebas
├── docs/       documentación del proyecto
├── data/       datos locales (no se suben al repositorio)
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

## Verificar el entorno

```powershell
python src/verificar_entorno.py            # revisa librerías
python src/verificar_entorno.py --camara   # además abre la webcam (ESC para salir)
```

## Hoja de ruta

- [x] E0: repositorio y entorno
- [ ] Captura de video desde webcam
- [ ] Detección de personas
- [ ] Seguimiento y línea virtual
- [ ] Registro de cruces con hora en CSV
- [ ] Adaptación a cronometraje de carreras

## Autor

Alonso — estudiante de Ingeniería Civil Informática.
