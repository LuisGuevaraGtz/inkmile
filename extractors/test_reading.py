import pytest
from .test_extract import book
from .test_packages import package


def test_odt_nested(tmp_path):
    result = package(
        tmp_path, "odt", {"content.xml": "<doc><p>Outer <p>Inner</p> End</p></doc>"}
    )
    assert result["chapters"][0]["text"] == "Outer Inner End"


def test_compression_limit(tmp_path):
    from zipfile import ZipFile, ZIP_DEFLATED
    from . import extract

    path = tmp_path / "large.docx"
    with ZipFile(path, "w", compression=ZIP_DEFLATED) as z:
        z.writestr("word/document.xml", "<p><t>Hello</t></p>")
        z.writestr("extra", b"A" * (2 * 1024**2))
    with pytest.raises(ValueError, match="Unsafe"):
        extract(path)


def test_html_flow(tmp_path):
    data = """<html xml:lang='es'><h1>El
    sol</h1><p>Una
 línea <i>con</i> <img alt='luz'>.</p>
    <p>El sol</p><span style='display: none'>oculto</span><table><tr><th>A</th><th>B</th></tr></table></html>"""
    r = book(tmp_path, "html", data)
    assert r["chapters"] == [
        {"title": "El sol", "text": "El sol\n\nUna línea con luz.\n\nEl sol\n\nA\n\nB"}
    ]
    assert r["lang"] == "es"


def test_txt_encoding(tmp_path):
    assert (
        book(tmp_path, "txt", "Mañana 🌞".encode("utf-32"))["chapters"][0]["text"]
        == "Mañana 🌞"
    )
    with pytest.raises(ValueError):
        book(tmp_path, "txt", b"GIF89a\0\0foo")


def test_epub_recovery(tmp_path):
    files = {
        "META-INF/container.xml": '<container><rootfile full-path="book.opf"/></container>',
        "book.opf": '<package><manifest><item id="a" href="a.html?x#s"/></manifest><spine><itemref idref="missing"/></spine></package>',
        "a.html": "<p>Sol y café</p>".encode("utf-16"),
    }
    r = package(tmp_path, "epub", files)
    assert r["warnings"] and r["chapters"][0]["text"] == "Sol y café"


@pytest.mark.parametrize("name", ["./bad", "a//b", "a/./b"])
def test_zip_alias(tmp_path, name):
    with pytest.raises(ValueError):
        package(tmp_path, "odt", {name: "x", "content.xml": "<p>Hello</p>"})


def test_docx_nested(tmp_path):
    doc = '<document><p><pPr><outlineLvl val="0"/></pPr><t>Inicio</t></p><p><t>Bien</t><cr/><t>hoy</t><del><t>old</t></del><txbxContent><p><t>Caja</t></p></txbxContent></p><p><t>Inicio</t></p></document>'
    r = package(tmp_path, "docx", {"word/document.xml": doc})
    assert r["chapters"] == [
        {"title": "Inicio", "text": "Inicio\n\nBien hoy\n\nCaja\n\nInicio"}
    ]


def test_fb2(tmp_path):
    r = book(
        tmp_path,
        "fb2",
        "<FictionBook><description><title-info><book-title>Sol</book-title><lang>es</lang></title-info></description><body><section><title><p>Luz</p></title><p>Ho<emphasis>la</emphasis></p><poem><v>Fin</v></poem></section></body><binary>junk</binary></FictionBook>",
    )
    assert r["title"] == "Sol" and r["lang"] == "es"
    assert r["chapters"] == [{"title": "Luz", "text": "Luz\n\nHola\n\nFin"}]


def test_pptx_order(tmp_path):
    files = {
        "ppt/presentation.xml": '<presentation xmlns:r="r"><sldIdLst><sldId r:id="b"/><sldId r:id="a"/></sldIdLst></presentation>',
        "ppt/_rels/presentation.xml.rels": '<Relationships><Relationship Id="a" Target="slides/slide1.xml"/><Relationship Id="b" Target="/ppt/slides/slide2.xml"/></Relationships>',
        "ppt/slides/slide1.xml": "<sld><p><t>Last</t></p></sld>",
        "ppt/slides/slide2.xml": "<sld><p><t>Fi</t><t>rst</t></p></sld>",
    }
    assert [c["text"] for c in package(tmp_path, "pptx", files)["chapters"]] == [
        "First",
        "Last",
    ]
