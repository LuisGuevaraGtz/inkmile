import pytest

import extractors


def book(tmp_path, ext, data):
    path = tmp_path / ("Sample." + ext)
    path.write_bytes(data if isinstance(data, bytes) else data.encode())
    return extractors.extract(str(path))


def test_txt(tmp_path):
    result = book(
        tmp_path,
        "TXT",
        "\ufeffCapítulo I\r\n El  sol.\n\nCapítulo II: Fin\nAdiós\u00ad.",
    )
    assert result == {
        "title": "Sample",
        "author": "",
        "lang": "",
        "warnings": [],
        "cover": None,
        "chapters": [
            {"title": "Capítulo I", "text": "Capítulo I\n\nEl sol."},
            {"title": "Capítulo II: Fin", "text": "Capítulo II: Fin\n\nAdiós."},
        ],
    }


@pytest.mark.parametrize(
    "ext,text",
    [
        ("md", "# Start\n\n**Hi** [there](https://example.org)\n\n## End\n\nDone"),
        (
            "html",
            '<html lang="en-US"><title>Book</title><meta name="author" content="A"><body><nav>Skip</nav><h1>Start</h1><p><b>Hi</b> there</p><script>evil</script><h2>End</h2>Done</body></html>',
        ),
    ],
)
def test_markup(tmp_path, ext, text):
    r = book(tmp_path, ext, text)
    assert r["chapters"] == [
        {"title": "Start", "text": "Start\n\nHi there"},
        {"title": "End", "text": "End\n\nDone"},
    ]
    if ext == "html":
        assert (r["title"], r["author"], r["lang"]) == ("Book", "A", "en")


def test_rtf(tmp_path):
    assert (
        book(tmp_path, "rtf", r"{\rtf1\ansi Hola\par Fin}")["chapters"][0]["text"]
        == "Hola\n\nFin"
    )


def test_invalid(tmp_path):
    with pytest.raises(ValueError):
        book(tmp_path, "txt", " ")
    with pytest.raises(ValueError):
        book(tmp_path, "exe", "Hi")
    assert book(tmp_path, "txt", b"caf\xe9")["warnings"]
