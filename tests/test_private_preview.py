import io
import wave
from types import SimpleNamespace
import core
from ui import Window
from PySide6.QtWidgets import QApplication


def test_private_audio(tmp_path, monkeypatch):
    class Synth:
        rate = 22050

        def __call__(self, text):
            return bytes(120)

    monkeypatch.setattr(core.voices, "load", lambda *args: Synth())
    audio = core.preview(
        tmp_path,
        dict(voice="es_MX-ald-medium", speed=1, threads=2, sample_text="Texto privado"),
    )
    assert not list(tmp_path.iterdir())
    with wave.open(io.BytesIO(audio)) as wav:
        assert wav.getnframes() == 60


def test_automatic_without_manual(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    win = Window(core.Store(tmp_path))
    win.store.paste("La casa de los vecinos en el parque", "Prueba")
    win.refresh()
    win.auto_voice.setChecked(True)
    win.dest.setText(str(tmp_path))
    monkeypatch.setattr(win, "advance", lambda: None)
    win.begin(False)
    assert win.batch and win.preview.isEnabled()
    win.close()
    app.processEvents()


def test_ambiguous_language_consistent(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(
        core,
        "choose_voice",
        lambda root, settings, lang: seen.append(lang) or "es_MX-ald-medium",
    )
    monkeypatch.setattr(core.voices, "load", lambda *a: SimpleNamespace(rate=1))
    import pytest

    with pytest.raises(TypeError):
        core.preview(
            tmp_path,
            dict(
                sample_text="The journey of the boy and the man in the park",
                sample_lang="",
                speed=1,
                threads=2,
            ),
        )
    assert seen == [""]
