"""Verifica que el entorno de E0 quedo bien instalado.

Uso:
    python src/verificar_entorno.py            # solo revisa librerias
    python src/verificar_entorno.py --camara   # ademas abre la webcam (ESC para salir)

No guarda imagenes ni video: solo muestra la camara en pantalla.
"""

import argparse
import platform
import sys

# --- Constantes ---
INDICE_CAMARA = 0          # webcam integrada del notebook
NOMBRE_VENTANA = "Prueba de camara - ESC para salir"
TECLA_ESC = 27
PYTHON_MINIMO = (3, 11)    # torch actual exige Python 3.11 o superior


def revisar_librerias() -> bool:
    """Importa cada libreria y muestra su version. Devuelve True si todo esta OK."""
    print(f"Python  : {platform.python_version()} ({sys.executable})")
    ok = sys.version_info[:2] >= PYTHON_MINIMO
    if not ok:
        print(f"  ERROR: se necesita Python {PYTHON_MINIMO[0]}.{PYTHON_MINIMO[1]} o superior")

    try:
        import cv2
        print(f"OpenCV  : {cv2.__version__}")
    except ImportError as e:
        print(f"OpenCV  : ERROR ({e})")
        ok = False

    try:
        import torch
        print(f"PyTorch : {torch.__version__} (CUDA disponible: {torch.cuda.is_available()})")
    except ImportError as e:
        print(f"PyTorch : ERROR ({e})")
        ok = False

    try:
        import ultralytics
        print(f"Ultralytics: {ultralytics.__version__}")
    except ImportError as e:
        print(f"Ultralytics: ERROR ({e})")
        ok = False

    return ok


def probar_camara(indice: int) -> bool:
    """Abre la camara y la muestra hasta presionar ESC. No guarda nada."""
    import cv2

    cap = cv2.VideoCapture(indice)
    if not cap.isOpened():
        print(f"Camara  : ERROR, no se pudo abrir el indice {indice}")
        return False

    print("Camara  : OK, presiona ESC en la ventana para salir")
    try:
        while True:
            leido, frame = cap.read()
            if not leido:
                print("Camara  : ERROR, no llegan cuadros")
                return False
            alto, ancho = frame.shape[:2]
            # putText sin tildes (OpenCV no dibuja caracteres especiales)
            cv2.putText(frame, f"Camara {indice} - {ancho}x{alto} - ESC para salir",
                        (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            cv2.imshow(NOMBRE_VENTANA, frame)
            if cv2.waitKey(1) & 0xFF == TECLA_ESC:
                return True
    finally:
        cap.release()
        cv2.destroyAllWindows()


def main() -> int:
    parser = argparse.ArgumentParser(description="Verifica el entorno del contador de personas.")
    parser.add_argument("--camara", action="store_true", help="abre la webcam para probarla")
    parser.add_argument("--indice", type=int, default=INDICE_CAMARA, help="indice de la camara")
    args = parser.parse_args()

    ok = revisar_librerias()
    if ok and args.camara:
        ok = probar_camara(args.indice)

    print("\nResultado:", "TODO OK" if ok else "HAY PROBLEMAS (revisa los ERROR de arriba)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
