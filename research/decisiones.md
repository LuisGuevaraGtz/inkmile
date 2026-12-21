# FoliVoz · decisiones técnicas

**Objetivo:** convertir documentos ES/EN en un M4B con capítulos en Windows y Linux. Una vez instalados los recursos, la conversión no debe necesitar red, cuenta ni subida del libro. Las propuestas de interfaz y ampliación no son una lista de funciones implementadas.

## Referentes y límites

Consulta: 21-12-2026. Las versiones son señales de actividad, no garantías de mantenimiento. Para los servicios comerciales se comprobó documentación pública, no la frecuencia de publicación ni el servicio de pago.

| Alternativa | Licencia y actividad observada | Qué adoptar y qué evitar |
|---|---|---|
| ElevenLabs Audiobooks | Servicio comercial sujeto a contrato; guía de importación y detección de capítulos. Las condiciones consultadas son para fuera del EEE.[1][21] | Revisar la división automática antes de narrar. No enviar manuscritos al servicio. |
| NaturalReader Personal | Producto propietario; la ayuda documenta texto y audio. Su FAQ de escritorio reserva la conversión MP3 al usuario de pago para uso personal.[2][32] | Facilitar la escucha de prueba; no confundir escuchar con obtener derechos de distribución. |
| Abogen | MIT; v1.3.1 añade interfaz web y exportación EPUB con audio.[5][20] | Tomar como referencia la selección de capítulos y la cola; evitar mantener dos interfaces. |
| ebook2audiobook | Apache-2.0 según el proyecto, motores aparte; versión observada v26.12.16. Admite M4B y metadatos.[3][4][22] | Priorizar un perfil de salida fiable frente a un selector de muchos motores y formatos. |

**Interfaz propuesta:** cola a la izquierda con estado, avance y pausa por libro; a la derecha, capítulos editables, portada y advertencias por página. Junto a la voz y velocidad, «Escuchar muestra»; junto al destino, «Crear M4B». Distinguir «Descargar» de «Usar instalada» para que el usuario sepa cuándo se conectará.

## Arquitectura y audio

- **Python 3.11 + PySide6:** los enlaces oficiales de Qt permiten compartir en Python la representación del libro entre edición, extracción y síntesis.[10] Ejecutar los trabajos fuera del hilo gráfico. Coste: distribuir intérprete, bibliotecas nativas y complementos Qt.
- **Rust + Tauri:** atractivo para una interfaz web con núcleo nativo, pero reescribir extractores y adaptadores exigiría repetir pruebas de fidelidad. **Híbrido Tauri + proceso Python:** reutiliza el núcleo, pero exige empaquetar el binario auxiliar por plataforma, definir permisos y sincronizar progreso, errores y cancelación.[11] No compensa para una sola interfaz.
- **Piper GPLv3**, rama de OHF-Voice, con API Python local y versión observada 1.9.2.[6][8] Se elige por integración directa y funcionamiento local. **Kokoro-82M** también es viable sin nube: pesos y biblioteca de referencia Apache-2.0; su ejemplo Python incorpora PyTorch y eSpeak NG.[7][9] Antes de cambiar, comparar en la misma CPU tiempo por minuto de audio, RAM máxima, tamaño instalado y escucha ciega ES/EN con cifras y nombres. No se ha medido superioridad acústica ni de velocidad.
- **FFmpeg local:** reunir PCM, calcular marcas en muestras y codificar AAC una vez en contenedor MP4 con extensión M4B. Usar metadatos de capítulos de FFmpeg y verificar con ffprobe duración, títulos, portada y límites; probar además la navegación en reproductores reales.[19]

## Del documento al texto narrable

| Entrada | Decisión y riesgo |
|---|---|
| PDF digital | pypdf para texto y metadatos. El PDF no garantiza orden semántico; revisar columnas, pies y guiones. Evaluar pdfplumber si hacen falta coordenadas o tablas; no sustituye al OCR.[12][30] |
| PDF escaneado o mixto | Solo en páginas sin texto aprovechable: rasterizar con pypdfium2, preparar imagen con Pillow y recurrir a Tesseract opcional con datos locales ES/EN. Si faltan, indicar páginas afectadas, sin duplicar la capa textual ni dar por completo un libro vacío.[24][25][13] |
| Texto, HTML, Markdown y RTF | Leer texto directamente; convertir Markdown a HTML y recorrer con BeautifulSoup4 conservando títulos y párrafos, sin ejecutar contenido. striprtf recupera texto, no la disposición visual.[27][26][28] |
| Libros y documentos XML | Para EPUB seguir el orden de lectura declarado, no el orden del ZIP. Usar defusedxml para XML no confiable; imponer aparte límites de descompresión, páginas y píxeles. No recuperar recursos remotos.[29] |

**Ampliaciones para evaluar:** DOCX complejo con python-docx (MIT) si hay pérdidas en estilos o tablas; PPTX por diapositiva con notas opcionales; MOBI sin DRM mediante conversor externo solo si conserva el índice. Exigir muestras ES/EN con orden esperado y errores visibles antes de anunciar compatibilidad.[31]

## Sources

[1] https://elevenlabs.io/docs/eleven-creative/products/audiobooks
[2] https://help.naturalreaders.com/en/articles/11543218-working-with-text-and-audio-personal-version
[3] https://github.com/DrewThomasson/ebook2audiobook/releases
[4] https://github.com/DrewThomasson/ebook2audiobook/wiki/Licensing-Information
[5] https://github.com/denizsafak/abogen
[6] https://github.com/OHF-Voice/piper1-gpl/releases
[7] https://huggingface.co/hexgrad/Kokoro-82M
[8] https://github.com/OHF-Voice/piper1-gpl
[9] https://github.com/hexgrad/kokoro
[10] https://doc.qt.io/qtforpython-6
[11] https://v2.tauri.app/develop/sidecar
[12] https://pypdf.readthedocs.io/en/stable/user/extract-text.html
[13] https://github.com/tesseract-ocr/tesseract
[19] https://ffmpeg.org/ffmpeg-formats.html
[20] https://github.com/denizsafak/abogen/releases
[21] https://elevenlabs.io/terms-of-use
[22] https://github.com/DrewThomasson/ebook2audiobook
[24] https://pypi.org/project/pypdfium2
[25] https://pypi.org/project/Pillow
[26] https://pypi.org/project/beautifulsoup4
[27] https://pypi.org/project/Markdown
[28] https://pypi.org/project/striprtf
[29] https://pypi.org/project/defusedxml
[30] https://pypi.org/project/pdfplumber
[31] https://pypi.org/project/python-docx
[32] https://www.naturalreaders.com/softwarefaq.html
