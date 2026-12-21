import json
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMessageBox
from .test_ui import window as window, wait
from .review import Editor


def test_corrupt_prefs(window):
    w = window
    for junk in [
        [],
        dict(
            lang="fr",
            dark="false",
            auto_voice=1,
            speed=float("nan"),
            dest=[],
            normalize="no",
            chapter=-10,
            paragraph=True,
            threads=999,
            kbps=11,
            rules={"": "x", "y": []},
            sample_text="private",
        ),
    ]:
        w.path.write_text(json.dumps(junk))
        other = type(w)(w.store)
        assert other.options() == w.options()
        assert not other.dark and other.lang == "es"
        assert "sample_text" not in other.prefs
        other.close()


def test_sidebar(window, monkeypatch):
    monkeypatch.setattr(QMessageBox, "question", lambda *_: QMessageBox.Yes)
    w = window
    w.voices.CATALOG = {"en_US-ljspeech-medium": dict(lang="en", label="raw", mb=50)}
    w.language.click()
    assert "LJ" in w.voice.currentText() and "English" in w.voice.currentText()
    defaults = w.options()
    assert defaults["auto_voice"] is False
    w.auto_voice.click()
    w.profile.setCurrentIndex(0)
    w.language.click()
    assert w.options()["auto_voice"] and w.options()["threads"] == 1
    w.reset.click()
    assert w.options() == defaults


def test_sample_private(window):
    w = window
    w.add_paths(["one.txt", "two.txt"])
    w.table.selectRow(1)
    w.store.prepare = lambda key: dict(chapters=[dict(text=key + " story")])
    seen = []
    w.core.preview = lambda root, opt: seen.append(opt)
    w.play = lambda _: None
    w.preview.click()
    wait(lambda: not w.worker)
    assert seen[0]["sample_text"] == "two story"
    w.save()
    assert "sample_text" not in w.options() and "story" not in w.path.read_text()


def test_chapters(window):
    book = dict(
        title="Story",
        author="",
        lang="en",
        cover=None,
        warnings=[],
        chapters=[dict(title="A", text="🌻 One Two"), dict(title="B", text="omit")],
    )
    d = Editor(window, "story", book)
    saved = []
    window.store.edit = lambda key, b: saved.append(b)
    d.list.item(1).setCheckState(Qt.Unchecked)
    cursor = d.text.textCursor()
    cursor.setPosition(7)
    d.text.setTextCursor(cursor)
    d.modify("split")
    assert "MB" in d.estimate.text()
    d.modify(-1)
    d.commit()
    assert [c["text"] for c in saved[0]["chapters"]] == ["Two", "🌻 One"]
    assert book["chapters"][1]["text"] == "omit"
