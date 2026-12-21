import codecs
import re
import warnings

import markdown
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning
from bs4.element import CData, NavigableString, Tag
from striprtf.striprtf import rtf_to_text

from .common import clean, metadata, section, structured

BLOCKS = set(
    "h1 h2 h3 h4 h5 h6 p br div section li tr td th caption article blockquote pre dt dd figure figcaption hr header footer aside main address".split()
)
SKIP = set("head title meta nav script style template iframe".split())
HIDDEN = re.compile(r"(?:^|;)\s*(?:display\s*:\s*none|visibility\s*:\s*hidden)\b", re.I)


def flow(soup, depth=0, heading=False, pre=False):
    if depth > 160:
        raise ValueError("HTML too deeply nested")
    for node in soup.children:
        if type(node) in (NavigableString, CData):
            yield (
                str(node) if pre else node.replace("\n", " ").replace("\r", " "),
                heading,
            )
        elif (
            not isinstance(node, Tag)
            or node.name in SKIP
            or node.has_attr("hidden")
            or str(node.get("aria-hidden", "")).lower() == "true"
            or HIDDEN.search(str(node.get("style", "")))
        ):
            continue
        elif node.name == "img":
            yield str(node.get("alt", "")), heading
        else:
            if node.name in BLOCKS:
                yield "\n", heading
            yield from flow(
                node,
                depth + 1,
                heading or node.name in ("h1", "h2", "h3"),
                pre or node.name == "pre",
            )
            if node.name in BLOCKS:
                yield "\n", heading


def paragraphs(soup):
    parts = []
    is_heading = False
    for text, heading in flow(soup):
        for i, piece in enumerate(text.split("\n")):
            if i:
                if parts:
                    yield "".join(parts), is_heading
                parts = []
            if piece:
                parts.append(piece)
                is_heading = heading
    if parts:
        yield "".join(parts), is_heading


def html(result, text, standalone=False):
    if text.count("<") > 500000:
        raise ValueError("HTML too complex")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", XMLParsedAsHTMLWarning)
        soup = BeautifulSoup(text, "html.parser")
    title = clean(soup.title.get_text()) if soup.title else ""
    if standalone:
        author = soup.find("meta", attrs={"name": re.compile("^author$", re.I)})
        metadata(
            result,
            title,
            str(author.get("content", "")) if author else "",
            str(soup.html.get("lang") or soup.html.get("xml:lang", ""))
            if soup.html
            else "",
        )
    structured(result, paragraphs(soup), title)


def decode(result, data):
    if data.startswith((codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE)):
        text = data.decode("utf-32")
    elif data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        text = data.decode("utf-16")
    else:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("cp1252", "replace")
            result["warnings"].append("Assumed Windows-1252 encoding; check accents.")
    if "\0" in text:
        raise ValueError("Binary or unsupported text encoding")
    return text


def text_file(result, path, ext):
    limit = 16 * 1024**2
    with path.open("rb") as source:
        data = source.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Text file too large")
    if ext == ".fb2":
        from .packages import fb2

        return fb2(result, data)
    text = decode(result, data)
    if ext == ".rtf":
        text = rtf_to_text(text, errors="replace")
    elif ext in (".md", ".markdown"):
        text = markdown.markdown(text, extensions=["fenced_code"])
    if ext in (".txt", ".rtf"):
        section(result, text)
    else:
        html(result, text, True)
