from reportlab.pdfgen.canvas import Canvas

from . import extract


def test_ocr_boundaries_and_timeout(tmp_path, monkeypatch):
    from . import pdf

    path = tmp_path / "empty.pdf"
    c = Canvas(str(path))
    c.showPage()
    c.drawString(20, 600, "12345")
    c.showPage()
    c.drawString(20, 600, "Last page.")
    c.save()

    def scan(exe, path, index, lang):
        if index:
            raise TimeoutError()
        return "Una narra-\nción\n\notro párrafo."

    from types import SimpleNamespace

    monkeypatch.setattr(pdf, "shutil", SimpleNamespace(which=lambda name: name))
    monkeypatch.setattr(pdf, "ocr", scan)
    r = extract(path)
    assert (
        r["chapters"][0]["text"]
        == "Una narración\n\notro párrafo.\n\n12345\n\nLast page."
    )
    assert "Page 2: OCR failed" in str(r["warnings"])


def test_outline_columns(tmp_path):
    path = tmp_path / "columns.pdf"
    c = Canvas(str(path), pagesize=(600, 800))
    c.drawString(40, 700, "Front matter.")
    c.showPage()
    for title in ["North", "South"]:
        c.bookmarkPage(title)
        c.addOutlineEntry(title, title)
        for i in range(3):
            c.drawString(40, 700 - i * 18, f"Left {i}.")
            c.drawString(330, 700 - i * 18, f"Right {i}.")
        c.showPage()
    c.save()
    result = extract(path)
    assert [ch["title"] for ch in result["chapters"]] == ["columns", "North", "South"]
    assert result["chapters"][0]["text"] == "Front matter."
    assert "column" in str(result["warnings"])
    for ch in result["chapters"][1:]:
        assert (
            ch["text"].split()
            == "Left 0. Right 0. Left 1. Right 1. Left 2. Right 2.".split()
        )


def test_wrap_and_margins(tmp_path):
    path = tmp_path / "story.pdf"
    c = Canvas(str(path), pagesize=(600, 800))
    expected = []
    for n in range(1, 5):
        c.drawString(40, 770, "The Daily")
        c.drawString(40, 690, f"En la tarde {n} caminamos por el")
        c.drawString(40, 675, "bosque silencioso.")
        c.drawString(40, 610, "The Daily")
        c.drawString(40, 550, "1984")
        c.drawString(40, 40, "Publisher")
        c.drawString(300, 20, f"Página {n} de 4")
        c.showPage()
        expected.extend(
            [
                f"En la tarde {n} caminamos por el bosque silencioso.",
                "The Daily",
                "1984",
            ]
        )
    c.save()
    assert extract(path)["chapters"][0]["text"] == "\n\n".join(expected)
