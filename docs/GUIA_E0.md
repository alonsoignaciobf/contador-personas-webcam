# E0 — Repositorio y entorno

> Guía de la etapa E0 tal como se usó al comenzar. El repositorio partió privado y hoy es público; la instalación vigente está resumida en el [README](../README.md).

## 1. Objetivo

Dejar el proyecto listo para trabajar: carpeta con estructura ordenada, entorno virtual con OpenCV + Ultralytics (PyTorch CPU), `.gitignore` que impide subir videos, imágenes, modelos y CSV, y el primer commit subido a un repo **privado** en GitHub, firmado solo con tu correo noreply.

## 2. Archivos

Están en la carpeta `contador-personas-webcam/` adjunta:

| Archivo | Para qué |
|---|---|
| `README.md` | Presentación del proyecto (apto para portafolio) |
| `requirements.txt` | `opencv-python` y `ultralytics` (sin versiones fijas) |
| `.gitignore` | Excluye `.venv/`, `__pycache__/`, `.env`, `*.pt`, videos, imágenes, `*.csv`, `data/`, `runs/` |
| `src/verificar_entorno.py` | Revisa versiones y (opcional) abre la webcam, sin guardar nada |
| `tests/.gitkeep`, `docs/.gitkeep`, `data/.gitkeep` | Para que Git registre las carpetas vacías |

Nota: al momento de escribir esto, PyTorch exige **Python 3.11 o superior**. Usa **Python 3.12**, que es la opción más segura.

## 3. Cómo ejecutarlo (PowerShell)

### 3.1 Revisar herramientas
```powershell
py -0            # debe listar 3.12 (si no, instálalo desde python.org)
git --version    # si no existe, instala "Git for Windows"
```

### 3.2 Crear la carpeta y el entorno
Copia la carpeta `contador-personas-webcam` donde guardes tus proyectos, ábrela en VS Code y en su terminal:
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```
Si PowerShell bloquea el script de activación, ejecuta una sola vez y vuelve a activar:
```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```
Instala las dependencias (descarga PyTorch, tarda unos minutos):
```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```
En VS Code: `Ctrl+Shift+P` → "Python: Select Interpreter" → el que está en `.venv`.

### 3.3 Verificar
```powershell
python src/verificar_entorno.py
python src/verificar_entorno.py --camara
```

### 3.4 Git local (correo solo en este repo)
Tu correo noreply está en GitHub → Settings → Emails (tiene forma `12345678+usuario@users.noreply.github.com`).
```powershell
git init -b main
git config user.name "TU_USUARIO_GITHUB"
git config user.email "ID+TU_USUARIO@users.noreply.github.com"
git config --show-origin user.email   # debe decir file:.git/config
```
(Sin `--global`: así no afecta a otros repos ni toca la configuración de otros equipos.)

### 3.5 Antes de crear el repo en GitHub
En github.com → Settings:
- **Password and authentication**: activa la autenticación en dos pasos (2FA).
- **Emails**: marca *Keep my email addresses private* y *Block command line pushes that expose my email*.

Crea el repo: **New repository** → nombre `contador-personas-webcam` → **Private** → **no** marques README, .gitignore ni licencia (ya los tienes) → Create.

## 4. Qué debería verse y cómo comprobarlo

- `verificar_entorno.py` muestra Python 3.12.x, versiones de OpenCV, PyTorch y Ultralytics, `CUDA disponible: False` (normal, es CPU) y termina con **TODO OK**.
- Con `--camara` se abre una ventana con tu webcam y el texto "Camara 0 - ...x... - ESC para salir". ESC la cierra. No se crea ningún archivo.
- `.gitignore` funciona:
  ```powershell
  git status --short                 # NO debe aparecer .venv ni __pycache__
  git check-ignore -v .venv yolov8n.pt prueba.csv video.mp4
  ```
  Cada ruta debe salir con la regla de `.gitignore` que la ignora (el archivo no tiene que existir).

## 5. Commit y push

```powershell
git add .
git status --short
git commit -m "chore: estructura inicial del proyecto y entorno"
git log --format="%an <%ae>"
```
**Antes de seguir**: la última línea debe mostrar tu usuario y el correo `...@users.noreply.github.com`. Si aparece otro correo (por ejemplo institucional), no hagas push: corrige con `git config user.email ...` y luego `git commit --amend --reset-author --no-edit`.

```powershell
git remote add origin https://github.com/TU_USUARIO_GITHUB/contador-personas-webcam.git
git push -u origin main
git tag -a e0 -m "E0: repositorio y entorno"
git push origin e0
```
El inicio de sesión lo hace Git Credential Manager en el navegador (no pegues contraseñas ni tokens en la terminal ni en el chat).
