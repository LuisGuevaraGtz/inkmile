# Compilar InkMile 0.2.0-alpha.1

Ejecuta los comandos desde la raíz del repositorio en el sistema de destino, con Python 3.11 de 64 bits. No hay compilación cruzada. Usa una copia de trabajo limpia: PyInstaller reemplaza `dist/InkMile` y utiliza `build/` para los archivos intermedios.

## Preparación

```sh
python -m venv .venv
# Linux: source .venv/bin/activate
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
python -m pip install -r dev.txt
python -m pytest
```

`dev.txt` incluye `requirements.txt`. Para probar sin pantalla, define `QT_QPA_PLATFORM=offscreen` solo durante las pruebas. Las pruebas de audio requieren `ffmpeg` y `ffprobe` en PATH.

## Elegir cómo proporcionar FFmpeg

- **PATH (predeterminado):** instala ambos programas desde una fuente de confianza. Comprueba `ffmpeg -version` y `ffprobe -version`. La receta exige ambos en PATH y no los copia. También deben estar en el PATH de la sesión gráfica del usuario final.
- **Incluirlos:** proporciona dos ejecutables independientes, preferiblemente estáticos, del sistema y arquitectura de destino, llamados `ffmpeg` y `ffprobe` (`.exe` en Windows). Obtén cada SHA-256 de una fuente autenticada independiente, no del fichero que vas a verificar. Añade las tres opciones del ejemplo a cualquier destino, sustituyendo los valores entre comillas. No cambies los archivos durante la compilación.

```sh
python distribution/build.py onedir --media-dir "ruta/bin" --ffmpeg-sha256 "SHA256_DE_FFMPEG" --ffprobe-sha256 "SHA256_DE_FFPROBE"
```

Si falta una suma o no coincide, se cancela el proceso. La receta no descarga FFmpeg ni voces. Al arrancar, el paquete da prioridad al directorio de sus ejecutables si contiene ambos programas. Antes de redistribuir, revisa las licencias de cada componente, incluidos Piper, Qt, los códecs y cualquier voz, y prepara los avisos y el código fuente correspondiente.

## Destinos

Cada destino vuelve a generar la carpeta completa desde `main.py`, con Piper, ONNX Runtime, PDFium y Qt Multimedia. No separes el ejecutable de `_internal`.

| Sistema | Comando | Resultado |
| --- | --- | --- |
| Ambos | `python distribution/build.py onedir` | `dist/InkMile/` |
| Windows x64 | `python distribution/build.py installer` | `dist/installer/InkMile-0.2.0-alpha.1-Setup.exe` |
| Linux x86_64 | `python distribution/build.py appimage` | `dist/appimage/InkMile-0.2.0-alpha.1-x86_64.AppImage` |

**Windows:** prepara Inno Setup 6.3 o posterior con español y `ISCC.exe` en PATH. El instalador es por usuario, sin elevación. Usa una carpeta exclusiva de la aplicación: al actualizar, el instalador retira copias antiguas de `ffmpeg.exe` y `ffprobe.exe`.

**Linux:** compila en la distribución más antigua compatible con las dependencias. Prepara Bash, las bibliotecas de Qt/audio y `appimagetool` con soporte para `--runtime-file` en PATH. Verifica previamente la herramienta y el runtime de tipo 2 de x86_64. Antes de compilar, ejecuta `export APPIMAGE_RUNTIME=/ruta/absoluta/al/runtime-x86_64`. No se solicita un runtime remoto. Para ejecutar el resultado, dale permiso de ejecución con `chmod +x`; si no hay FUSE, prueba `--appimage-extract-and-run`.

## Comprobaciones

El instalador y la AppImage generan `SHA256SUMS` en sus carpetas respectivas. En Linux usa `(cd dist/appimage && sha256sum -c SHA256SUMS)`. En PowerShell compara `(Get-FileHash dist/installer/*.exe -Algorithm SHA256).Hash` con `Get-Content dist/installer/SHA256SUMS`. Estas sumas detectan cambios, no autentican al autor.

Prueba el paquete fuera del repositorio y sin Python instalado. Con una voz local ya preparada, desconecta la red, abre un PDF de prueba, escucha la vista previa y exporta un M4B. Comprueba capítulos y audio con `ffprobe -show_chapters -show_streams archivo.m4b`. Si dependes del PATH, comprueba también que las bibliotecas de Qt incluidas no interfieran con el FFmpeg del sistema.

## Automatización

`tests.yml` ejecuta pruebas en `ubuntu-24.04` y `windows-2025` en push y PR de repositorios públicos. Ejecuta `Installer candidates` manualmente desde `main`. Sin `draft` valida y descarta los paquetes. Tras revisar licencias y fuentes del runtime, `draft` crea un borrador y verifica las descargas y sumas de ambas plataformas. Nunca publiques un borrador incompleto. La publicación final es manual.

Esta edición usa `online.py`, NSIS y AppImage en lugar de PyInstaller. Incluye uv y fuentes, no voces. El primer inicio necesita Internet para instalar Python, FFmpeg, ffprobe y demás dependencias en el perfil del usuario. Las voces se descargan por separado. OCR requiere Tesseract. El desinstalador conserva el entorno de Python, voces y trabajos. Paquetes sin firma.
