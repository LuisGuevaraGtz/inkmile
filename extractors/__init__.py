from pathlib import Path

from .markup import text_file

EXTENSIONS = (
    ".txt",
    ".md",
    ".markdown",
    ".html",
    ".htm",
    ".xhtml",
    ".rtf",
    ".docx",
    ".pptx",
    ".fb2",
    ".odt",
    ".epub",
    ".pdf",
)


def extract(path):
    path = Path(path)
    ext = path.suffix.lower()
    if ext not in EXTENSIONS:
        raise ValueError("Unsupported file extension")
    if not path.is_file() or path.stat().st_size > 256 * 1024**2:
        raise ValueError("Invalid or oversized input")
    result = {
        "title": path.stem,
        "author": "",
        "lang": "",
        "cover": None,
        "warnings": [],
        "chapters": [],
    }
    if ext in (".docx", ".odt", ".epub", ".pptx"):
        from .packages import package

        package(result, path, ext)
    elif ext == ".pdf":
        from .pdf import pdf

        pdf(result, path)
    else:
        text_file(result, path, ext)
    if not result["chapters"]:
        raise ValueError("No readable text. " + " ".join(result["warnings"][:3]))
    return result
