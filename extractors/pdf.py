import math
import re
import shutil
import subprocess
from io import BytesIO
from threading import Lock

from pypdf import PdfReader

from .common import metadata, section

# PDFium must not be called simultaneously from multiple worker threads.
_RENDER = Lock()


def render(path, index):
    import pypdfium2 as pdfium

    with _RENDER, pdfium.PdfDocument(str(path)) as doc:
        page = doc[index]
        width, height = page.get_size()
        if not all(math.isfinite(n) and 0 < n <= 20000 for n in (width, height)):
            raise ValueError("Invalid page size")
        scale = min(3, 4000 / max(width, height))
        bitmap = page.render(scale=scale, grayscale=True)
        data = BytesIO()
        bitmap.to_pil().save(data, "PNG")
        return data.getvalue()


def ocr(exe, path, index, lang):
    languages = "spa+eng" if lang != "en" else "eng+spa"
    proc = subprocess.run(
        [exe, "stdin", "stdout", "-l", languages],
        input=render(path, index),
        capture_output=True,
        timeout=40,
        check=True,
    )
    return proc.stdout.decode("utf-8", "replace").strip()


def pdf(result, path):
    pages = []
    exe = shutil.which("tesseract")
    with path.open("rb") as stream:
        reader = PdfReader(stream)
        if reader.is_encrypted:
            raise ValueError("Encrypted PDF not supported")
        if len(reader.pages) > 5000:
            raise ValueError("Too many PDF pages")
        meta = reader.metadata
        title = meta.title if meta else ""
        author = meta.author if meta else ""
        metadata(
            result,
            "" if title == "untitled" else title,
            "" if author == "anonymous" else author,
            str(reader.root_object.get("/Lang", "")),
        )
        for i, page in enumerate(reader.pages):
            try:
                text = page.extract_text().strip()
            except Exception:  # noqa: BLE001 - isolate malformed pages for OCR
                text = ""
            if not any(c.isalpha() for c in text):
                notice = f"Page {i + 1}: OCR "
                if not exe:
                    notice += "unavailable (Tesseract not found)."
                else:
                    try:
                        scan = ocr(exe, path, i, result["lang"])
                        text = scan or text
                        notice += "used; verify text." if scan else "found no text."
                    except Exception as exc:  # noqa: BLE001 - retain other readable pages
                        notice += f"failed ({type(exc).__name__})."
                result["warnings"].append(notice)
            pages.append(re.sub(r"(?<=[^\W\d_])-\s*\n(?=[a-záéíóúñ])", "", text))
    section(result, "\n\n".join(pages))
