import pytest
import core
import threading
from types import SimpleNamespace


def test_light_rows(tmp_path):
    store = core.Store(tmp_path)
    i = store.paste("Hola mundo", "Título")
    store.update(
        i, status="running", progress=45, samples=1200, detail="Capítulo", elapsed=1.5
    )
    assert store.summaries()[0]["book"] == {"title": "Título"}
    assert store.summaries()[0]["progress"] == store.get(i)["progress"] == 45
    store = core.Store(tmp_path)
    assert store.get(i)["status"] == "paused" and store.get(i)["samples"] == 1200
    store.remove(i)
    assert store.summaries() == []


@pytest.mark.parametrize(
    "text,lang",
    [
        ("El libro de la noche y los días en la ciudad", "es"),
        ("The story of the sea and the hills by the road", "en"),
        ("NASA SQL 2026", ""),
    ],
)
def test_language(tmp_path, text, lang):
    s = core.Store(tmp_path)
    assert s.get(s.paste(text, "title"))["book"]["lang"] == lang


def test_auto(tmp_path, monkeypatch):
    monkeypatch.setattr(
        core,
        "voices",
        SimpleNamespace(
            CATALOG={"v": {"lang": "es"}, "w": {"lang": "en"}},
            installed=lambda root, k: k == "w",
        ),
    )
    assert core.choose_voice(tmp_path, dict(voice="v", auto_voice=True), "en") == "w"
    assert core.choose_voice(tmp_path, dict(voice="v"), "en") == "v"
    with pytest.raises(ValueError):
        core.choose_voice(tmp_path, dict(voice="w", auto_voice=True), "es")


def test_preview(tmp_path, monkeypatch):
    calls = []

    def say(text):
        calls.append(text)
        return bytes(1000)

    say.rate = 22050
    monkeypatch.setattr(core.voices, "load", lambda *a: say)
    core.preview(
        tmp_path,
        dict(
            voice="es_MX-ald-medium",
            speed=1,
            threads=2,
            sample_text="El SQL es útil.",
            rules={"SQL": "ese cu ele"},
        ),
    )
    assert calls == ["El ese cu ele es útil."]


def test_early_stop(tmp_path):
    s = core.Store(tmp_path)
    i = s.add("not_found.txt")
    stop = threading.Event()
    stop.set()
    s.run(i, {}, stop)
    assert s.get(i)["status"] == "paused"


def test_limit_pronunciation():
    with pytest.raises(ValueError):
        list(core.segments("a", {"a": "a " * 10000}))


def test_nonrecursive_pronunciation():
    assert list(
        core.segments(
            "UNAM y México", {"UNAM": "universidad de México", "México": "Méjico"}
        )
    ) == ["universidad de México y Méjico"]
