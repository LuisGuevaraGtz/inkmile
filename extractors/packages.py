import re
from stat import S_ISLNK
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, BadZipFile
from xml.etree.ElementTree import ParseError
from zlib import error as CompressionError

from defusedxml.ElementTree import fromstring

from .common import clean, metadata, structured


def safe(name):
    if (
        not name
        or name.startswith("/")
        or ":" in name
        or "\\" in name
        or any(p in ("", ".", "..") for p in name.removesuffix("/").split("/"))
        or "\0" in name
    ):
        raise ValueError("Unsafe archive path")
    return name


def package(result, path, ext):
    try:
        load_package(result, path, ext)
    except (
        BadZipFile,
        CompressionError,
        ParseError,
        EOFError,
        NotImplementedError,
    ) as exc:
        raise ValueError("Invalid or corrupt archive") from exc


def load_package(result, path, ext):
    with ZipFile(path) as z:
        infos = z.infolist()
        if len(infos) > 10000 or sum(i.file_size for i in infos) > 256 * 1024**2:
            raise ValueError("Unsafe archive size")
        seen = set()
        for i in infos:
            if (
                safe(i.filename) in seen
                or i.orig_filename != i.filename
                or S_ISLNK(i.external_attr >> 16)
                or i.file_size > 64 * 1024**2
                or i.file_size > max(1024**2, 500 * i.compress_size)
                or i.flag_bits & 1
                or i.compress_type not in (ZIP_STORED, ZIP_DEFLATED)
            ):
                raise ValueError("Unsafe archive entry")
            seen.add(i.filename)
        if ext == ".epub":
            epub(result, z)
        elif ext == ".pptx":
            pptx(result, z)
        else:
            office(result, z, ext == ".docx")


def epub(result, z):
    from io import BytesIO
    from posixpath import dirname, join, normpath
    from urllib.parse import unquote

    from PIL import Image

    from .markup import html, decode

    container = xml(z, "META-INF/container.xml")
    root = container.find(".//{*}rootfile")
    if root is None:
        raise ValueError("Missing EPUB rootfile")
    opf = safe(root.get("full-path"))
    doc = xml(z, opf)
    info(result, doc)
    items = {i.get("id"): i for i in doc.findall(".//{*}manifest/{*}item")}

    def resolve(item):
        href = unquote(re.split("[?#]", item.get("href", ""), 1)[0], errors="strict")
        if not href or href.startswith("/"):
            raise ValueError("Unsafe EPUB reference")
        return safe(normpath(join(dirname(opf), href)))

    cover = doc.find('.//{*}meta[@name="cover"]')
    key = cover.get("content") if cover is not None else "cover"
    image = next(
        (i for i in items.values() if "cover-image" in i.get("properties", "").split()),
        items.get(key),
    )
    if image is not None:
        try:
            data = read(z, resolve(image))
            with Image.open(BytesIO(data), formats=["PNG", "JPEG"]) as im:
                if im.width * im.height > 16000000:
                    raise ValueError("Large image")
                im.verify()
            result["cover"] = data
        except (ValueError, OSError, SyntaxError, Image.DecompressionBombError):
            result["warnings"].append("Invalid or unsupported EPUB cover.")
    seen = set()

    def chapters():
        for ref in doc.findall(".//{*}spine/{*}itemref"):
            if ref.get("linear") != "no":
                yield items.get(ref.get("idref"))
        if not result["chapters"]:
            result["warnings"].append("No readable EPUB spine; trying manifest order.")
            for item in items.values():
                if item.get("media-type") in (
                    "application/xhtml+xml",
                    "text/html",
                ) or re.split("[?#]", item.get("href", ""), 1)[0].lower().endswith(
                    (".html", ".htm", ".xhtml")
                ):
                    yield item

    for item in chapters():
        if item is None:
            result["warnings"].append("Missing EPUB spine item.")
            continue
        if "nav" in item.get("properties", "").split():
            continue
        name = resolve(item)
        if name in seen:
            continue
        seen.add(name)
        if name not in z.NameToInfo or item.get(
            "media-type", "application/xhtml+xml"
        ) not in ("application/xhtml+xml", "text/html"):
            result["warnings"].append("Missing or unsupported EPUB chapter.")
            continue
        html(result, decode(result, read(z, name)))


def read(z, name):
    if name not in z.NameToInfo:
        raise ValueError("Missing archive entry")
    if z.getinfo(name).file_size > 16 * 1024**2:
        raise ValueError("Unsafe entry size")
    with z.open(name) as source:
        data = source.read(16 * 1024**2 + 1)
    if len(data) != z.getinfo(name).file_size:
        raise ValueError("Invalid archive size")
    return data


def xml(z, name):
    return parse(read(z, name))


def parse(data):
    if data.count(b"<") > 1000000:
        raise ValueError("XML too complex")
    return fromstring(data, forbid_dtd=True)


def info(result, root):
    def field(name):
        return root.findtext(".//{*}" + name, "")

    metadata(
        result,
        field("title"),
        field("creator") or field("initial-creator"),
        field("language"),
    )


def local(node):
    return node.tag.rsplit("}", 1)[-1]


def office(result, z, word):
    meta = "docProps/core.xml" if word else "meta.xml"
    if meta in z.NameToInfo:
        info(result, xml(z, meta))
    doc = xml(z, "word/document.xml" if word else "content.xml")
    if word:
        structured(result, word_lines(doc))
        return
    structured(result, odt_lines(doc))


def odt_lines(doc):
    pending = [doc]
    while pending:
        p = pending.pop()
        if local(p) not in ("p", "h"):
            pending.extend(reversed(p))
            continue
        for e in p.iter():
            if local(e) in ("s", "tab", "line-break"):
                e.text = " "
        line = "".join(p.itertext())
        heading = local(p) == "h"
        yield line, heading


def visible(node, depth=0):
    if depth > 160:
        raise ValueError("Document too deeply nested")
    if local(node) in ("del", "moveFrom"):
        return
    yield node
    if local(node) == "AlternateContent":
        if len(node):
            yield from visible(node[0], depth + 1)
        return
    for child in node:
        yield from visible(child, depth + 1)
    if local(node) == "p":
        yield None


def word_lines(doc):
    parts = []
    heading = False
    parents = []
    for node in visible(doc):
        if node is None:
            if parts:
                yield "".join(parts), heading
            parts = []
            heading = parents.pop()
            continue
        tag = local(node)
        if tag == "p":
            parents.append(heading)
            if parts:
                yield "".join(parts), heading
            parts = []
            heading = False
        elif tag == "t":
            parts.append(node.text or "")
        elif tag in ("tab", "br", "cr", "ptab"):
            parts.append(" ")
        elif tag == "noBreakHyphen":
            parts.append("-")
        elif tag == "pStyle":
            heading |= any(
                v.lower().startswith(("heading", "título", "titulo"))
                for v in node.attrib.values()
            )
        elif tag == "outlineLvl":
            heading |= any(v in "012345678" for v in node.attrib.values())
    if parts:
        yield "".join(parts), heading


def pptx(result, z):
    if "docProps/core.xml" in z.NameToInfo:
        info(result, xml(z, "docProps/core.xml"))
    slides = xml(z, "ppt/presentation.xml")
    rels = xml(z, "ppt/_rels/presentation.xml.rels")
    targets = {
        r.get("Id"): r.get("Target", "")
        for r in rels
        if r.get("TargetMode", "Internal") == "Internal"
    }
    seen = set()
    for slide in slides.findall(".//{*}sldIdLst/{*}sldId"):
        key = next((v for k, v in slide.attrib.items() if k.endswith("}id")), None)
        target = targets.get(key, "")
        name = safe(target[1:] if target.startswith("/") else "ppt/" + target)
        if (
            not key
            or not re.fullmatch(r"ppt/slides/[^/]+\.xml", name)
            or name not in z.NameToInfo
        ):
            result["warnings"].append("Missing or unsupported slide.")
            continue
        if name in seen:
            continue
        seen.add(name)
        lines = [clean(line) for line, _ in word_lines(xml(z, name)) if clean(line)]
        if lines:
            result["chapters"].append(
                {"title": lines[0][:150], "text": "\n\n".join(lines)}
            )


def fb2(result, data):
    doc = parse(data)
    if local(doc) != "FictionBook":
        raise ValueError("Invalid FB2")
    meta = doc.find("./{*}description/{*}title-info")
    if meta is not None:
        authors = [
            " ".join(
                n.text or ""
                for n in a
                if local(n) in ("first-name", "middle-name", "last-name", "nickname")
            )
            for a in meta.findall("./{*}author")
        ]
        metadata(
            result,
            meta.findtext("{*}book-title") or "",
            ", ".join(authors),
            meta.findtext("{*}lang") or "",
        )
    for body in doc.findall("./{*}body"):
        structured(result, fb_lines(body))


def fb_lines(node, depth=0):
    if depth > 160:
        raise ValueError("FB2 too deeply nested")
    tag = local(node)
    if tag == "title":
        yield " ".join("".join(p.itertext()) for p in node) or node.text or "", True
    elif tag in ("p", "v", "subtitle", "text-author", "td", "th", "date"):
        yield "".join(node.itertext()), False
    else:
        for child in node:
            yield from fb_lines(child, depth + 1)
