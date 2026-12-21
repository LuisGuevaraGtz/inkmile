# Registro histórico · 0.1.0-alpha.1

Estado actual: [versión 0.2.0-alpha.1](validacion-02.md). Las limitaciones y mediciones siguientes corresponden a la versión anterior.

Nombre propuesto: InkMile. La consulta de repositorios de GitHub `inkmile in:name` no devolvió resultados al elegirlo; no es una validación de marcas. [Investigación y decisiones](../research/decisiones.md) · [Licencias](../research/avisos.md) · [Voces](../voices/LICENSES.md).

## Arquitectura y recuperación

`main.py` toma un bloqueo de instancia por carpeta. `ui` gestiona preferencias, revisión y una cola secuencial con tareas Qt en segundo plano. `extractors.extract` produce título, autor, idioma, portada binaria opcional, advertencias y capítulos ordenados (título y texto). Se pueden incorporar lectores a `extractors` sin cambiar el motor. `core.Store` persiste la instantánea en SQLite y las muestras PCM mono de 16 bits en carpetas por UUID. No hay servidor ni reproductor propio.

El original se abre para lectura; se guarda su hash al extraer. Al reanudar se usa la instantánea, no se vigila la ruta original. La clave de cada fragmento combina posición, huella de modelo/configuración, velocidad, frecuencia, texto tras las reglas y pausa. Se sincroniza el PCM y se reemplaza antes de confirmar en SQLite. Al reiniciar, trabajos activos pasan a pausados. Para reutilizar se valida firma, tamaño y SHA-256. El audio se puede recuperar incluso tras interrumpir la codificación, pero se repite esa codificación final. Un cambio de orden puede invalidar fragmentos posteriores. No se hace deduplicación entre libros. Un corte entre publicar el resultado y confirmar la fila podría dejar un segundo libro con sufijo al reintentar.

`voices` verifica el modelo y JSON, carga Piper/ONNX Runtime una vez por libro en CPU. `mux` transmite el PCM a FFmpeg; los intervalos se calculan en muestras incluyendo pausas. La normalización ajusta la base temporal tras remuestrear. Se verifican AAC mono, duración, capítulos y portada con ffprobe antes de publicar. No se reemplaza un destino existente. En volúmenes sin enlaces duros hay una reserva exclusiva alternativa (probada mediante error simulado); no se ha probado en tarjetas físicas. Los temporales se conservan hasta quitar la tarea. No hay aislamiento de procesos para los lectores.

## Matriz de entrada

| Entrada | Comprobado con datos sintéticos | Límites |
|---|---|---|
| TXT y texto pegado | Texto y estructura por patrones | Saltos de línea pueden fragmentar párrafos |
| Markdown, HTML | Encabezados y texto sin scripts | .markdown, .htm y .xhtml comparten lectores; no se comprobaron todas las extensiones. No hay reconocimiento perfecto del contenido principal |
| DOCX, ODT | XML y estructura de prueba | Sin fidelidad de maquetación ni macros |
| EPUB | Orden del spine, estructura de prueba | No garantiza índice NCX/nav exacto, sin DRM |
| RTF | Texto de prueba | No conserva estilos complejos |
| PDF | Texto, escaneo con Tesseract inglés, rechazo de cifrado | OCR selectivo si no hay letras; faltan datos spa en el equipo. Sin garantía para columnas, índices y encabezados repetidos |

## Reproducir las pruebas

Desde la raíz, con `dev.txt` instalado y ffmpeg/ffprobe del sistema:

```sh
export QT_QPA_PLATFORM=offscreen
python -m pytest -q
python -m ruff check .
# Tras descargar Ald y LJSpeech en la aplicación, usa la carpeta que contiene voices/:
export INKMILE_TEST_MODELS="$HOME/.inkmile"
python -m pytest -q
python benchmark.py "$INKMILE_TEST_MODELS" ./samples --threads 2 --kbps 64
```

En desarrollo local se usó `.cache/demo` en vez de datos personales. La prueba de interfaz convierte dos libros mediante el botón real con conexiones de sockets de Python bloqueadas. La de interrupción termina un proceso después de escribir el primer fragmento, vuelve a abrir la cola y exige que la fecha de modificación del PCM no cambie. No equivale a desconectar físicamente el equipo. Pruebas sin modelos: 49 aprobadas y dos omitidas; con modelos: 51 aprobadas. Ruff sin incidencias. Ver `tests/test_live.py` y `tests/test_safety.py`. Las capturas se generaron con `INKMILE_SCREENSHOTS=1` en Qt offscreen, con documentos sintéticos y ocultando rutas privadas.

## Rendimiento observado

Omarchy x86-64, i5-8400T, Python 3.11, dos hilos de inferencia, salida mono a 64 kbps solicitados, sin normalización en el benchmark. Una ejecución por voz, dos capítulos con portada original de prueba. [Mediciones JSON](benchmark.json).

| Voz | Audio s | Extracción s | Carga s | Síntesis y E/S s | Codificación y verificación s | Total s | RTF | MiB pico | CPU proceso | PCM bytes | M4B bytes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Ald MX | 16.7491 | 0.0830 | 0.7808 | 0.8873 | 0.5723 | 2.3233 | 0.1387 | 326.54 | 162.7% | 738636 | 146309 |
| LJSpeech US | 14.0788 | 0.0034 | 0.6837 | 0.7473 | 0.4477 | 1.8820 | 0.1337 | 329.40 | 137.1% | 620876 | 124533 |

RTF = tiempo total / duración. Escalado aritmético de estas muestras: 8.32 y 8.02 min por hora, no mediciones de un libro de una hora. Pico RSS sumado del proceso y sus hijos cada 50 ms, puede contar memoria compartida dos veces. CPU del proceso principal (100% por núcleo), no incluye ffmpeg. Síntesis y E/S es el resto del tiempo, no inferencia aislada. Se decodificaron los M4B completos con FFmpeg por separado. Costes significativos en carga, inferencia y codificación nativas; sin evidencia que justifique otra cadena Rust. Pendientes mediciones largas, OCR y evaluación auditiva comparativa.

## Estado y próximos pasos

- Verificado en Linux desde fuentes: flujo local, pausa, recuperación, reintento de fragmentos dañados, procesamiento por lotes y salida M4B. Para Android ver [guía](guia.md). No se ha evaluado el audio por escucha humana ni la reproducción en altavoces.
- Implementado sin validación completa: descarga y reproducción de muestra desde la interfaz, voces Claude y Joe, receta Windows, CI y comportamiento en equipos limpios. El instalador Windows no se compiló. La AppImage local generó un M4B de dos capítulos con `--appimage-extract-and-run --smoke`, Qt offscreen y `INKMILE_TEST_MODELS` en Omarchy. El primer intento falló por mezclar libav de Qt con FFmpeg del sistema; se corrigió restaurando la ruta del cargador para procesos externos. Usa FFmpeg externo, no es un paquete público autosuficiente. Sin validar ejecución por montaje FUSE.
- Prioridad antes de una beta: auditoría de binarios y permisos de voces, prueba de instalación/desinstalación en Windows 11 y distribuciones limpias, OCR español, pruebas de libros largos, escucha y compatibilidad Android. Mejorar mensajes bilingües, configuración de CPU, restablecimiento, avisos de invalidación, selección de voz por idioma y costes de refrescar libros grandes.
- Pendiente: reconocimiento de idioma por texto, filtros configurables de referencias/tablas/código, normalización lingüística más allá de Piper, estimación de tamaño, formularios por libro, fusión de documentos, formatos adicionales, navegación PDF avanzada. No se incluyen clonación, DRM, servidor ni reproductor por alcance y privacidad.

## Publicación manual, solo con autorización

1. Revisar nombre, licencia, historial, plantillas, `SECURITY.md` y [compilación](../distribution/README.md). Revisar el origen y obligaciones de cada binario y cada modelo. No incluir `.cache`, la base, libros, modelos ni muestras generadas sin aclarar las condiciones de salida.
2. Solo tras aprobación crear un repositorio vacío en la cuenta elegida. Añadir el remoto con `git remote add origin URL_APROBADA` y subir `git push -u origin main`. Revisar que CI pase y habilitar informes privados. Los runners de compilación son manuales y requieren un entorno confiable preconfigurado, no ejecutar contenido de forks en equipos personales.
3. Para cada versión actualizar `VERSION` en `distribution/build.py`, README y CHANGELOG según SemVer; repetir pruebas, compilación y validación en equipos limpios. Etiquetar el commit aprobado con `git tag -a vX.Y.Z -m 'InkMile X.Y.Z'` y subir únicamente esa etiqueta. Preparar un borrador en Releases con la plantilla, los artefactos verificados, hashes, licencias y fuentes correspondientes. Publicar solo tras revisión manual. No se configuró publicación automática.
