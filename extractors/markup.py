import warnings

import markdown
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning
from striprtf.striprtf import rtf_to_text

from .common import clean, metadata, section


def html(result, text, standalone=False):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", XMLParsedAsHTMLWarning)
        soup = BeautifulSoup(text, "html.parser")
    title = soup.title.get_text(strip=True) if soup.title else ""
    if standalone:
        author = soup.find("meta", attrs={"name": "author"})
        metadata(
            result,
            title,
            author.get("content") if author else "",
            soup.html.get("lang") if soup.html else "",
        )
    for tag in soup.select(
        "head,title,meta,nav,script,style,noscript,svg,template,iframe,[hidden],[aria-hidden=true]"
    ):
        tag.decompose()
    headings = set()
    for tag in soup.find_all(
        [
            "h1",
            "h2",
            "h3",
            "h4",
            "h5",
            "h6",
            "p",
            "br",
            "div",
            "section",
            "li",
            "tr",
            "td",
            "article",
            "blockquote",
            "pre",
        ]
    ):
        if tag.name in ("h1", "h2", "h3"):
            headings.add(clean(tag.get_text()))
        tag.insert_before("\n")
        tag.insert_after("\n")
    section(result, soup.get_text().replace("\r", ""), clean(title), headings)


def text_file(result, path, ext):
    if path.stat().st_size > 16 * 1024**2:
        raise ValueError("Text file too large")
    data = path.read_bytes()
    try:
        text = data.decode(
            "utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
        )
    except UnicodeDecodeError:
        text = data.decode("cp1252", "replace")
        result["warnings"].append("Assumed Windows-1252 encoding; check accents.")
    if ext == ".rtf":
        text = rtf_to_text(text, errors="replace")
    elif ext in (".md", ".markdown"):
        text = markdown.markdown(text, extensions=["fenced_code"])
    if ext in (".txt", ".rtf"):
        section(result, text)
    else:
        html(result, text, True)
