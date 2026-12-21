from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from defusedxml.ElementTree import fromstring

from .common import clean, metadata, section


def safe(name):
    if (
        not name
        or name.startswith("/")
        or ":" in name
        or "\\" in name
        or ".." in name.split("/")
        or "\0" in name
    ):
        raise ValueError("Unsafe archive path")
    return name


def package(result, path, ext):
    with ZipFile(path) as z:
        infos = z.infolist()
        if len(infos) > 10000 or sum(i.file_size for i in infos) > 256 * 1024**2:
            raise ValueError("Unsafe archive size")
        seen = set()
        for i in infos:
            if (
                safe(i.filename) in seen
                or i.flag_bits & 1
                or i.compress_type not in (ZIP_STORED, ZIP_DEFLATED)
            ):
                raise ValueError("Unsafe archive entry")
            seen.add(i.filename)
        if ext == ".epub":
            epub(result, z)
        else:
            office(result, z, ext == ".docx")


def epub(result, z):
    from io import BytesIO
    from posixpath import dirname, join, normpath
    from urllib.parse import unquote

    from PIL import Image

    from .markup import html

    container = xml(z, "META-INF/container.xml")
    root = container.find(".//{*}rootfile")
    if root is None:
        raise ValueError("Missing EPUB rootfile")
    opf = safe(root.get("full-path"))
    doc = xml(z, opf)
    info(result, doc)
    items = {i.get("id"): i for i in doc.findall(".//{*}manifest/{*}item")}

    def resolve(item):
        href = unquote(item.get("href", "").split("#")[0])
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
    for ref in doc.findall(".//{*}spine/{*}itemref"):
        if ref.get("linear") == "no":
            continue
        item = items.get(ref.get("idref"))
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
        html(result, read(z, name).decode("utf-8-sig", "replace"))


def read(z, name):
    if name not in z.NameToInfo:
        raise ValueError("Missing archive entry")
    if z.getinfo(name).file_size > 16 * 1024**2:
        raise ValueError("Unsafe entry size")
    return z.read(name)


def xml(z, name):
    return fromstring(read(z, name), forbid_dtd=True)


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
    lines = []
    headings = set()
    for p in doc.iter():
        if local(p) not in ("p", "h"):
            continue
        if word:
            line = "".join(
                (e.text or "") if local(e) == "t" else " "
                for e in p.iter()
                if local(e) in ("t", "br", "tab")
            )
            heading = any(
                v.lower().startswith(("heading", "título", "titulo"))
                for e in p.iter()
                if local(e) == "pStyle"
                for v in e.attrib.values()
            )
        else:
            for e in p.iter():
                if local(e) in ("s", "tab", "line-break"):
                    e.text = " "
            line = "".join(p.itertext())
            heading = local(p) == "h"
        lines.append(line)
        if heading:
            headings.add(clean(line))
    section(result, "\n".join(lines), headings=headings)
