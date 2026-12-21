# FoliVoz · guía de la alfa

## Instalar y empezar

En Linux x86-64, si tienes la AppImage local de prueba, abre Propiedades → Permisos → Permitir ejecutar y haz doble clic. Si FUSE falla, ejecuta `./FoliVoz-0.2.0-alpha.1-x86_64.AppImage --appimage-extract-and-run` desde su carpeta. Esta compilación necesita ffmpeg y ffprobe del sistema; todavía no es un instalador universal. Para usar el código fuente consulta el [README](../README.md). Windows: receta experimental, sin instalador validado. No hay mínimos certificados. Referencia: i5 de 6 núcleos, 16 GB, sin GPU dedicada. Reserva varios GB para libros largos.

1. Lee las [condiciones de las voces](../voices/LICENSES.md). Selecciona Ald (español mexicano) o LJSpeech (inglés estadounidense). Descargar contacta con Hugging Face y sus servidores de archivos, sin enviar texto. Escuchar utiliza el comienzo del documento seleccionado; sin documento, sintetiza una frase de ejemplo. El audio de la muestra se reproduce desde memoria. Las versiones anteriores pudieron dejar `preview.wav` en la carpeta de datos; la actualización no borra archivos previos. No compartas esa carpeta. Ya no necesitas Internet para esa voz.
2. Arrastra documentos locales, usa Añadir o copia texto y pulsa Pegar. Cada fila será un libro. Usa las flechas para cambiar el orden. Para un lote mixto instala ambas voces y activa Elegir voz según el idioma. Se usan metadatos o una heurística ES/EN. Si el texto es ambiguo, se usa la voz seleccionada si está instalada o la primera instalada. Revisa el idioma antes de convertir. Si falta la voz detectada se indica el error sin descargarla automáticamente.
3. Revisar abre el texto extraído. Corrige el título, autor, idioma de metadatos, portada, nombres y contenido de capítulos. Cambiar el nombre del marcador no cambia la frase narrada. Marca los capítulos a narrar. Los desmarcados se conservan para que puedas reactivarlos. Para separar un capítulo, coloca el cursor y pulsa Dividir aquí. La estimación de tiempo y MB se basa en palabras, velocidad y bitrate; no es una duración medida. Guarda antes de convertir. Si faltan páginas o hay OCR, compara con el original.
4. Elige carpeta y calidad (64 kbps inicialmente). Usa una carpeta local que admita enlaces duros, no directamente una tarjeta FAT/exFAT. En Opciones avanzadas, escribe una sustitución literal por línea, p. ej. `SQL=ese cu ele`. Distingue mayúsculas. Las pausas están en milisegundos. Selecciona el perfil Equilibrado para empezar. Restablecer recupera los ajustes iniciales de narración.

   Atajos: Ctrl+O añade archivos, Ctrl+Mayús+V pega, Ctrl+R revisa, Alt+↑/↓ reordena, Ctrl+Enter convierte, Ctrl+P pausa y Ctrl+Mayús+O abre la carpeta.
5. Convertir cola procesa en orden y continúa ante errores. Pausar solicita detenerse al terminar el fragmento; durante la extracción o el empaquetado puede tardar. Al volver, Reanudar usa las opciones actuales: conserva la misma voz, velocidad, pausas y reglas para reutilizar el audio. Cambiarlas puede regenerar fragmentos. La calidad AAC se aplica al final. Se conserva la copia del texto: si cambias el original, vuelve a añadirlo.
6. Abrir usa tu aplicación predeterminada. Para cancelar, pausa y quita la fila; se pierde el avance de esa tarea, no el libro generado ni el original. Quitar también limpia el audio temporal de trabajos completados. El texto pegado se guarda en SQLite sin un TXT separado. Quitar no es un borrado seguro. No borres la carpeta completa: la salida predeterminada también está ahí.

## Problemas frecuentes

- Error de voz: comprueba espacio y conexión solo para descargar; reinstala el modelo si no pasa SHA-256. Sin sonido: revisa salida del sistema y Qt Multimedia.
- Sin texto: verifica que no esté cifrado, instala Tesseract y sus idiomas para escaneos, o pega texto. Este programa no elimina DRM. Para varias columnas, revisa el orden manualmente.
- Fallo al finalizar: comprueba FFmpeg, ffprobe, permisos, espacio, soporte de enlaces duros y portada. Reintenta sin cambiar la narración. Si falla el arranque, abre desde terminal. Para restablecer preferencias cierra y renombra `preferences.json` en `~/.folivoz`. No compartas la base de datos.

## Galaxy A56 · prueba manual pendiente

Copia los dos M4B de `samples/` por USB a una carpeta local del teléfono, un subdirectorio por libro. Añade la carpeta a Smart AudioBook Player o Sirin. En modo avión revisa portada, título y autor. En El faro comprueba que el segundo marcador «Una señal» lleva a unos 9,82 s; vuelve al primero, escucha hasta el final, prueba 1,25×, cierra a mitad y verifica que al volver conserva la posición. Anota versión del reproductor y diferencias. El progreso depende del reproductor.
