import threading
from pathlib import Path
import pytest


def test_queue(tmp_path):
    from core import Store

    s = Store(tmp_path)
    a, b = [s.add(n) for n in ["a", "b"]]
    s.move(b, -1)
    assert [r["id"] for r in Store(tmp_path).rows()] == [b, a]
    s.remove(b)
    assert s.rows()[0]["id"] == a


def test_recovery(tmp_path, monkeypatch):
    import core
    from types import SimpleNamespace

    s = core.Store(tmp_path)
    p = tmp_path / "in.txt"
    p.write_text("a")
    i = s.add(str(p))
    stop = threading.Event()
    calls = []

    def speak(text):
        calls.append(text)
        if len(calls) == 2:
            stop.set()
        return bytes([len(calls), 0]) * 100

    speak.rate = 1000

    def encode(parts, rate, markers, *args):
        assert len(parts) == 3 and markers == [("Uno", 0, 300), ("Dos", 300, 400)]
        args[-1].write_bytes(b"book")

    monkeypatch.setattr(
        core,
        "voices",
        SimpleNamespace(
            load=lambda *a: speak,
            fingerprint=lambda k: k,
            CATALOG={"a": dict(lang="es")},
        ),
    )
    monkeypatch.setattr(core, "mux", SimpleNamespace(encode=encode))
    book = dict(
        title="../Test",
        author="",
        lang="",
        cover=None,
        warnings=[],
        chapters=[dict(title="Uno", text="ABC\n\nDos"), dict(title="Dos", text="Tres")],
    )
    s.edit(i, book)
    opts = dict(
        voice="a",
        speed=1,
        threads=1,
        kbps=64,
        dest=str(tmp_path),
        chapter=60,
        paragraph=40,
        normalize=False,
        rules={"ABC": "uno"},
    )
    s.run(i, opts, stop)
    assert s.rows()[0]["status"] == "paused"
    sorted(tmp_path.rglob("*.pcm"))[1].write_bytes(b"bad")
    stop.clear()
    s = core.Store(tmp_path)
    s.run(i, opts, stop)
    assert calls == ["uno", "Dos", "Dos", "Tres"]
    out = Path(s.rows()[0]["output"])
    assert out.parent == tmp_path
    s.clean(i)
    assert out.exists() and not list(tmp_path.rglob("*.pcm"))


def test_segments():
    from core import segments

    text = ("Árbol. señor 3.14, dos " + "x" * 600 + " ") * 100
    parts = list(segments(text, {}))
    assert max(map(len, parts)) <= 360
    assert "".join("".join(parts).split()) == "".join(text.split())


def test_space(tmp_path, monkeypatch):
    import core
    from types import SimpleNamespace

    monkeypatch.setattr(core.shutil, "disk_usage", lambda p: SimpleNamespace(free=1))
    with pytest.raises(OSError):
        core.space(tmp_path)
