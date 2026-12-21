# FoliVoz · 0.2.0-alpha.1 | Validación local

## Resultados reproducibles

Omarchy x86-64, i5-8400T, CPU, Python 3.11 y Qt 6.12.1. Pruebas solo con datos sintéticos. Los modelos se instalan por separado y se usan en modo local. Desde la raíz, tras preparar `dev.txt` y FFmpeg:

```sh
export QT_QPA_PLATFORM=offscreen
export FOLIVOZ_TEST_MODELS="$HOME/.folivoz" # raíz que contiene voices/ con Ald y LJ Speech
python -m pytest -q
python -m ruff check .
python -m ruff format --check .
python bench_queue.py
python endurance.py "$FOLIVOZ_TEST_MODELS" --chapters 24
```

- Base anterior: 51 pruebas. Tras corregir el almacenamiento de muestras y la selección automática, 115 aprobadas (sin omisiones con modelos locales). El lote bilingüe incluyó un EPUB dañado entre cuatro entradas válidas: solo falló ese archivo y se decodificaron los cuatro M4B, con idioma comprobado. También se probaron la prevención de redirecciones HTTP, los cuadros de texto anidados DOCX, la conservación del estado pausado al editar, la voz de reserva para idioma ambiguo, procesos interrumpidos, comprobación de PCM, GUI con Piper, exclusiones reversibles, entradas dañadas y validación FFmpeg. Rutas de pruebas aisladas; sin simular la síntesis en los dos tests de `tests/test_live.py`.
- [Lectura de cola](queue.json): 20 libros con 560.000 caracteres y 256 KiB de portada cada uno. Mediana de 11 consultas, misma base: 28,1449 ms leyendo registros completos frente a 0,4591 ms leyendo resúmenes (61,3× en esta operación, no en la síntesis). Pico de asignaciones Python con tracemalloc en consulta aparte: 17.039.412 frente a 12.758 bytes. No es RSS del programa. Lectura de resúmenes con índice de cobertura; título y progreso por separado para evitar reescribir o transportar contenido voluminoso en cada refresco. Conserva las tablas originales, añade tablas auxiliares y usa WAL. No usar dos versiones sobre la misma cola a la vez.
- [Prueba de duración](endurance.json): 24 capítulos de texto repetido, 120 fragmentos. Selección automática de Ald desde un ajuste inicial en inglés. A dos hilos, AAC 64 kbps con normalización y portada: 1.306,414 s de audio en 115,483 s, incluyendo pausa y reapertura de la cola, sin contar la extracción previa ni la decodificación independiente. RTF 0,0884. Se conservaron sin reescritura los 35 PCM ya generados. Salida de 10.078.793 bytes; 57.612.872 bytes PCM. Se revisaron títulos, duración, portada y decodificación completa. Una ejecución, no un libro de varias horas ni una prueba de escucha.
- Aplicación empaquetada: `--appimage-extract-and-run --smoke` con Qt offscreen, modelo real y FFmpeg externo. La salida tiene capítulos Uno y Dos; ffprobe y decodificación independiente sin errores. No se probó FUSE ni instalación limpia.

## Qué cambia

La GUI muestra progreso, recursos, apertura de carpetas, atajos y advertencias al cambiar opciones de trabajos pausados. La muestra puede leer el documento. El editor permite dividir y elegir capítulos sin perder los excluidos, y aproxima duración y tamaño. El motor elige una voz instalada según metadatos o palabras indicativas en español/inglés cuando la opción está activa. Las sustituciones se aplican una sola vez. Se reutiliza como máximo un modelo, invalidado por cambios. La publicación registra la identidad local del archivo para reconocer una interrupción entre publicar y marcar terminado; no reemplaza la validación de PCM ni es una firma criptográfica.

PDF añade marcadores y tratamiento conservador de márgenes y líneas. Las posibles columnas se señalan para revisión, sin garantía de orden. Se refuerzan controles de paquetes y lectores existentes y se añaden PPTX (orden de diapositivas) y FB2. Se validan el contenedor y los metadatos M4B. Los tests usan ejemplos mínimos y no garantizan todos los dialectos de estos formatos.

## Límites antes de publicar

Windows, otros Linux y Galaxy A56 no validados; el paquete local necesita FFmpeg/ffprobe. Faltan OCR español en este equipo, valoración auditiva, informes de instalación en sistema limpio, auditoría de licencias y modelos, ensayo de varias horas, filtros avanzados y comprobación de accesibilidad con lector de pantalla. La detección de idioma puede fallar. No se prueban apagones físicos ni sistemas de archivos remotos. La nueva vista previa de audio usa memoria; los datos de la cola y los fragmentos sí quedan en disco. No compartir el directorio de datos. El archivo fuente original no se vuelve a leer tras editar o pausar: para incorporar cambios externos hay que reimportarlo. [Guía](guia.md) · [Empaquetado](../distribution/README.md) · [Histórico](ingenieria.md).
