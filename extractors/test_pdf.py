import shutil

import pytest
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from . import extract


@pytest.fixture
def mixed(tmp_path):
    path = tmp_path / "mixed.pdf"
    c = Canvas(str(path), pagesize=(400, 200))
    c.setTitle("Stories")
    c.setAuthor("Writer")
    c.drawString(20, 150, "Chapter 1")
    c.drawString(20, 100, "Real text.")
    c.showPage()
    img = Image.new("RGB", (800, 400), "white")
    ImageDraw.Draw(img).text(
        (40, 130), "Printed words", font=ImageFont.load_default(size=65), fill="black"
    )
    c.drawImage(ImageReader(img), 0, 0, width=400, height=200)
    c.save()
    return str(path)


@pytest.mark.skipif(not shutil.which("tesseract"), reason="requires Tesseract")
def test_scan(mixed):
    r = extract(mixed)
    assert (r["title"], r["author"]) == ("Stories", "Writer")
    text = r["chapters"][0]["text"]
    assert "Real text." in text and "Printed words" in text
    assert (
        len(r["warnings"]) == 1
        and "OCR" in r["warnings"][0]
        and "2" in r["warnings"][0]
    )


def test_unavailable(mixed, monkeypatch):
    monkeypatch.setenv("PATH", "")
    r = extract(mixed)
    assert r["chapters"] == [{"title": "Chapter 1", "text": "Chapter 1\n\nReal text."}]
    assert "Tesseract" in str(r["warnings"])


def test_encrypted(tmp_path):
    path = tmp_path / "locked.pdf"
    c = Canvas(str(path), encrypt="test")
    c.drawString(20, 20, "Test")
    c.save()
    with pytest.raises(ValueError, match="[Ee]ncrypted"):
        extract(str(path))
