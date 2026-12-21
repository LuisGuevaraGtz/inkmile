import re
import unicodedata

HEADING = re.compile(
    r"(?:(?:chapter|cap[ií]tulo|part|parte|book|libro)\s+(?:\d+|[ivxlcdm]+|one|two|three|uno|dos|tres|primero|segundo|tercero)\b.*|prologue|epilogue|prólogo|epílogo|introducción|introduction)",
    re.IGNORECASE,
)


def clean(text):
    return " ".join(
        unicodedata.normalize(
            "NFC", re.sub(r"[\x00-\x08\x0e-\x1f\xad\u200b\ufeff]", "", text)
        ).split()
    )


def section(result, text, fallback=None, headings=()):
    structured(
        result,
        (
            (line, bool(headings) and clean(line) in headings)
            for line in text.splitlines()
        ),
        fallback,
    )


def structured(result, paragraphs, fallback=None):
    title = fallback or result["title"]
    lines = []

    def flush():
        if lines:
            result["chapters"].append({"title": title, "text": "\n\n".join(lines)})
            lines.clear()

    for line, heading in paragraphs:
        line = clean(line)
        if not line:
            continue
        if heading or (len(line) <= 150 and HEADING.fullmatch(line)):
            flush()
            title = line
        lines.append(line)
    flush()


def metadata(result, title="", author="", lang=""):
    result["title"] = clean(title or "") or result["title"]
    result["author"] = clean(author or "")
    code = (lang or "").strip().lower().replace("_", "-").split("-")[0]
    result["lang"] = code if code in ("en", "es") else ""
