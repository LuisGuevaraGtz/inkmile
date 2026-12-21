import math
import re
import shutil
import subprocess
from collections import Counter
from dataclasses import dataclass
from io import BytesIO
from threading import Lock

from pypdf import PdfReader

from .common import HEADING, clean, metadata, section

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


@dataclass(slots=True)
class Line:
    text: str
    x: float = 0
    y: float = 0
    size: float = 0
    margin: tuple | None = None


def _margin(line, number, height):
    label = clean(line.text).casefold()
    position = round(100 * line.y / height)
    match = re.fullmatch(
        r"(?:page\s+|p[áa]g(?:ina|\.)\s+)?(\d{1,4})(?:\s*(?:/|of|de)\s*\d{1,4})?",
        label.strip(" -–—"),
    )
    if match:
        return position, "folio", int(match[1]) - number
    if label and not HEADING.fullmatch(label) and not label.endswith((".", "!", "?")):
        return position, "running", label
    return None


def _lines(page, number, warnings):
    fragments = []

    def visit(text, cm, tm, font, size):
        if text.strip():
            x = tm[4] * cm[0] + tm[5] * cm[2] + cm[4]
            y = tm[4] * cm[1] + tm[5] * cm[3] + cm[5]
            fragments.append(Line(text.strip(), x, y, size * abs(cm[3])))

    text = page.extract_text(visitor_text=visit)
    raw = [s.strip() for s in text.splitlines() if s.strip()]
    # Visitor fragments may duplicate forms or split lines. Never substitute
    # their text unless the complete sequence matches plain extraction.
    width = float(page.cropbox.width)
    if width > 0 and not page.rotation:
        # Tables can look like columns too. Flag overlapping bands without
        # changing the author's reading order.
        left = set()
        right = set()
        for f in fragments:
            x = (f.x - float(page.cropbox.left)) / width
            if x < 0.35:
                left.add(round(f.y / 12))
            elif 0.48 <= x <= 0.8:
                right.add(round(f.y / 12))
        if len(left & right) >= 2:
            warnings.append(f"Page {number}: possible columns; verify reading order.")
    if raw != [f.text for f in fragments] or page.rotation:
        return [Line(s) for s in raw]
    box = page.cropbox
    height = float(box.height)
    for f in fragments:
        f.x -= float(box.left)
        f.y -= float(box.bottom)
    body = [f for f in fragments if 0.1 * height <= f.y <= 0.9 * height]
    if height > 0 and body:
        low, high = min(f.y for f in body), max(f.y for f in body)
        for f in fragments:
            if (f.y > high + 2 * f.size or f.y < low - 2 * f.size) and len(
                f.text
            ) <= 80:
                f.margin = _margin(f, number, height)
    return fragments


def _wrap(a, b):
    if a.margin or b.margin or HEADING.fullmatch(a.text) or HEADING.fullmatch(b.text):
        return False
    if a.size and not (
        0.5 * b.size <= a.y - b.y <= 1.8 * b.size
        and abs(a.x - b.x) <= 2 * b.size
        and abs(a.size - b.size) < 1
    ):
        return False
    return not a.text.endswith((".", "!", "?", ":", "…")) and (
        b.text[0].islower() or (len(a.text) >= 45 and b.text[0].isalpha())
    )


def _paragraphs(lines):
    paragraphs = []
    previous = None
    for line in lines:
        if not line.text:
            previous = None
            continue
        if previous and _wrap(previous, line):
            if re.search(r"[^\W\d_][-\xad]$", previous.text) and line.text[0].islower():
                paragraphs[-1] = paragraphs[-1][:-1] + line.text
            else:
                paragraphs[-1] += " " + line.text
        else:
            paragraphs.append(line.text)
        previous = line
    return "\n\n".join(paragraphs)


def _bookmarks(reader, warnings):
    starts = {}
    try:
        pending = list(reversed(reader.outline))
        while pending:
            item = pending.pop()
            if isinstance(item, list):
                pending.extend(reversed(item))
                continue
            index = reader.get_destination_page_number(item)
            title = clean(item.title or "")
            if title and index is not None and 0 <= index < len(reader.pages):
                starts.setdefault(index, title)
    except Exception:
        warnings.append("Invalid PDF bookmarks; verify chapter boundaries.")
    return starts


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
        starts = _bookmarks(reader, result["warnings"])
        for i, page in enumerate(reader.pages):
            try:
                lines = _lines(page, i + 1, result["warnings"])
            except Exception:
                try:
                    lines = [
                        Line(s.strip())
                        for s in page.extract_text().splitlines()
                        if s.strip()
                    ]
                except Exception:
                    lines = []
            if not any(c.isalpha() for line in lines for c in line.text):
                notice = f"Page {i + 1}: OCR "
                if not exe:
                    notice += "unavailable (Tesseract not found)."
                else:
                    try:
                        scan = ocr(exe, path, i, result["lang"])
                        if scan:
                            lines = [Line(s.strip()) for s in scan.splitlines()]
                        notice += "used; verify text." if scan else "found no text."
                    except Exception as exc:  # noqa: BLE001 - retain other readable pages
                        notice += f"failed ({type(exc).__name__})."
                result["warnings"].append(notice)
            pages.append(lines)
    counts = Counter(
        key for lines in pages for key in {line.margin for line in lines if line.margin}
    )
    repeated = {
        key for key, count in counts.items() if count >= max(3, len(pages) * 0.5)
    }
    texts = []
    for lines in pages:
        kept = [line for line in lines if line.margin not in repeated]
        texts.append(_paragraphs(kept or lines))
    boundaries = sorted({0, *starts, len(texts)})
    for start, end in zip(boundaries, boundaries[1:]):
        text = "\n\n".join(texts[start:end])
        if start in starts:
            # Explicit destinations take precedence over guessed headings.
            paragraphs = [clean(s) for s in text.splitlines() if s.strip()]
            content = "\n\n".join(filter(None, paragraphs))
            if content:
                result["chapters"].append({"title": starts[start], "text": content})
        else:
            section(result, text)
