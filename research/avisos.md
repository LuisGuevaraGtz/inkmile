# InkMile · empaquetado y licencias

**Criterio de distribución:** tratar InkMile integrado con Piper como obra combinada bajo GPLv3. Este inventario preliminar no sustituye los textos de licencia, los avisos ni el código fuente de una versión distribuida.[8][15]

## Qué entregar junto a cada versión

1. **Aplicación y Piper.** El paquete local piper-tts 1.9.2 declara GPL-3.0-or-later. Para distribuir la aplicación bajo GPLv3, conservar atribuciones, avisos de garantía y licencia; identificar cambios y fechas. Si se ofrecen binarios por descarga, facilitar allí mismo acceso equivalente sin coste adicional al código fuente correspondiente exacto, incluidos cambios y guiones de compilación e instalación. Añadir información de instalación cuando corresponda según §6. El uso privado sin distribución no exige publicar el proyecto.[6][8][15]
2. **PySide6 y Qt.** Hay opciones LGPLv3, GPLv3 y comercial; revisar cada módulo y complemento, pues algunos solo ofrecen GPL en la edición libre. Para piezas LGPLv3, preferir bibliotecas dinámicas sustituibles, identificar su uso, adjuntar GPLv3 y LGPLv3, facilitar el fuente correspondiente de las bibliotecas distribuidas y permitir modificación e ingeniería inversa para depurar esos cambios. No bloquear la sustitución mediante el instalador.[10][17]
3. **FFmpeg y ffprobe.** Preferir ejecutables externos identificables. Si se incluyen, registrar procedencia, versión, configuración y dependencias. FFmpeg parte de LGPL-2.1-o-posterior; activar componentes GPL cambia el régimen y `--enable-version3` puede cambiar la versión aplicable. Excluir compilaciones `--enable-nonfree`. Entregar avisos, licencia y fuentes correspondientes de la compilación redistribuida. Revisar posibles patentes de códecs según territorio; la licencia de software no resuelve esa cuestión.[14]
4. **Extracción y OCR.** Conservar textos originales, atribuciones, condiciones y exclusiones de garantía de los paquetes instalados. Para Apache-2.0, incluir la licencia, señalar archivos modificados y reproducir los avisos pertinentes de NOTICE si existe.[35]

| Componente | Licencia observada y revisión necesaria |
|---|---|
| pypdf y striprtf | BSD-3-Clause.[23][28] |
| pypdfium2 y PDFium | El paquete declara BSD-3-Clause, Apache-2.0 y licencias adicionales. Conservar el directorio de licencias de la compilación concreta, no solo la del envoltorio.[24] |
| Pillow y BeautifulSoup4 | MIT-CMU y MIT respectivamente; revisar también las bibliotecas de imagen incluidas.[25][26] |
| Python-Markdown y defusedxml | BSD-3-Clause y PSFL respectivamente.[27][29] |
| Tesseract opcional | Motor Apache-2.0. Si se redistribuye, inventariar por separado Leptonica y cada archivo de datos lingüísticos.[13] |

Licencias contrastadas con metadatos del entorno local cuando estaban disponibles. **Pendiente por artefacto:** inventariar también CPython, Shiboken, ONNX Runtime, fonemizadores, complementos y demás dependencias transitivas. Registrar versión, origen, suma de verificación, licencia y ubicación del fuente. No asumir que la licencia del motor cubre voces, libros, portadas o derechos de publicación del audio. Las fichas de voces se gestionan aparte.

## Paquete recomendado y aceptación

Preparar una carpeta autocontenida por sistema y arquitectura con PyInstaller en modo directorio, no un ejecutable único que extrae componentes al arrancar. Construir en cada sistema de destino; así también resulta más sencillo inspeccionar y sustituir las bibliotecas Qt.[18][17]

Separar recursos descargables y datos del usuario de la instalación. Incluir avisos consultables sin red. En Windows y Linux limpios, sin Python del sistema ni conexión, probar una voz ya instalada, rutas con tildes, PDF mixto con y sin OCR, pausa y reanudación y lectura del M4B. Si FFmpeg o la voz se suministran aparte, comprobar que su ausencia genera instrucciones claras antes de iniciar un trabajo. No se ha validado aún ningún instalador.

## Sources

[6] https://github.com/OHF-Voice/piper1-gpl/releases
[8] https://github.com/OHF-Voice/piper1-gpl
[10] https://doc.qt.io/qtforpython-6
[13] https://github.com/tesseract-ocr/tesseract
[14] https://ffmpeg.org/legal.html
[15] https://www.gnu.org/licenses/gpl-3.0.html
[17] https://www.qt.io/licensing/open-source-lgpl-obligations
[18] https://pyinstaller.org/en/stable/operating-mode.html
[23] https://pypi.org/project/pypdf
[24] https://pypi.org/project/pypdfium2
[25] https://pypi.org/project/Pillow
[26] https://pypi.org/project/beautifulsoup4
[27] https://pypi.org/project/Markdown
[28] https://pypi.org/project/striprtf
[29] https://pypi.org/project/defusedxml
[35] https://www.apache.org/licenses/LICENSE-2.0
