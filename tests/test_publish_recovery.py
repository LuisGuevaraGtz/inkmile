from pathlib import Path
from threading import Event
from types import SimpleNamespace
import pytest
import core
import mux


@pytest.mark.parametrize("replace", [False, True])
def test_interrupted_publication(tmp_path, monkeypatch, replace):
    store = core.Store(tmp_path)
    i = store.paste("hola mundo", "Prueba")
    settings = dict(
        voice="a",
        speed=1,
        threads=1,
        kbps=64,
        dest=str(tmp_path),
        chapter=60,
        paragraph=40,
        normalize=False,
        rules={},
    )

    def speak(text):
        return bytes(8000)

    speak.rate = 16000
    monkeypatch.setattr(
        core,
        "voices",
        SimpleNamespace(
            load=lambda *a: speak,
            fingerprint=lambda k: k,
            CATALOG={"a": dict(lang="es")},
        ),
    )
    monkeypatch.setattr(
        mux, "encode", lambda *args: args[-1].write_bytes(b"validated-book")
    )
    publish = mux.publish

    def interrupted(src, dest):
        publish(src, dest)
        raise SystemExit

    monkeypatch.setattr(mux, "publish", interrupted)
    with pytest.raises(SystemExit):
        store.run(i, settings, Event())
    result = tmp_path / "Prueba.m4b"
    if replace:
        result.write_bytes(b"different")
    store = core.Store(tmp_path)
    assert store.get(i)["status"] == ("paused" if replace else "done")
    if not replace:
        assert Path(store.get(i)["output"]) == result
        assert store.get(i)["progress"] == 100
    assert len(list(tmp_path.glob("*.m4b"))) == 1
