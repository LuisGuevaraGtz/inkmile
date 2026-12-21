from io import BytesIO
from zipfile import ZipFile

import pytest
from PIL import Image

from . import extract


def package(tmp_path, ext, files):
    path = tmp_path / ("book." + ext)
    with ZipFile(path, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    return extract(str(path))


def test_epub(tmp_path):
    buf = BytesIO()
    Image.new("RGB", (8, 8)).save(buf, "PNG")
    files = {
        "META-INF/container.xml": '<container><rootfiles><rootfile full-path="B/book.opf"/></rootfiles></container>',
        "B/book.opf": "<package>"
        + META
        + '<manifest><item id="a" href="a.xhtml"/><item id="b" href="b%20c.xhtml"/><item properties="cover-image" id="i" href="../i.png"/></manifest><spine><itemref idref="b"/><itemref idref="a"/></spine></package>',
        "B/a.xhtml": "<h1>Last</h1>",
        "B/b c.xhtml": "<h1>First</h1>",
        "i.png": buf.getvalue(),
    }
    r = package(tmp_path, "epub", files)
    assert [c["title"] for c in r["chapters"]] == ["First", "Last"]
    assert r["cover"] == buf.getvalue() and r["title"] == "Sol"


META = "<metadata><title>Sol</title><creator>A</creator><language>es-MX</language></metadata>"


@pytest.mark.parametrize(
    "ext,files",
    [
        (
            "docx",
            {
                "word/document.xml": '<w:document xmlns:w="w"><w:body><w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Luz</w:t></w:r></w:p><w:p><w:r><w:t>Ho</w:t><w:t>la</w:t></w:r></w:p></w:body></w:document>',
                "docProps/core.xml": META,
            },
        ),
        (
            "odt",
            {
                "content.xml": '<office xmlns:t="text"><t:h>Luz</t:h><t:p>Ho<t:span>la</t:span></t:p></office>',
                "meta.xml": META,
            },
        ),
    ],
)
def test_office(tmp_path, ext, files):
    r = package(tmp_path, ext, files)
    assert r["chapters"] == [{"title": "Luz", "text": "Luz\n\nHola"}]
    assert (r["title"], r["author"], r["lang"]) == ("Sol", "A", "es")


@pytest.mark.parametrize(
    "files",
    [
        {"../bad": "x", "content.xml": "<p>Hello</p>"},
        {"content.xml": '<!DOCTYPE p [<!ENTITY a "bad">]><p>&a;</p>'},
    ],
)
def test_unsafe(tmp_path, files):
    with pytest.raises(ValueError, match="[Uu]nsafe|Forbidden"):
        package(tmp_path, "odt", files)
