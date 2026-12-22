import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import sys
import threading
import time
from types import SimpleNamespace
from pathlib import Path
import pytest
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from PySide6.QtCore import QMimeData, QUrl


class Store:
    def __init__(self, root):
        self.root = root
        self.data = []
        self.calls = []

    def rows(self):
        return self.data.copy()

    def add(self, path):
        key = Path(path).stem
        self.data.append(
            dict(
                id=key,
                path=path,
                status="pending",
                progress=0,
                detail="",
                output="",
                book=None,
                settings={},
                elapsed=0,
            )
        )
        return key

    def paste(self, text, title):
        self.add(title + ".txt")
        self.data[-1]["detail"] = text

    def move(self, key, d):
        i = self.data.index(self.row(key))
        self.data.insert(i + d, self.data.pop(i))

    def remove(self, key):
        self.data.remove(self.row(key))

    def row(self, key):
        return next(x for x in self.data if x["id"] == key)

    def run(self, key, settings, stop):
        self.calls.append((key, settings, threading.current_thread()))
        row = self.row(key)
        row.update(status="running", progress=25, elapsed=20)
        if stop.wait(0.08):
            row.update(status="paused")
            return
        row.update(status="done", progress=100, output="book.m4b")


@pytest.fixture
def window(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setitem(
        sys.modules,
        "voices",
        SimpleNamespace(
            CATALOG={"v": dict(label="Voice", lang="en", mb=5)},
            installed=lambda *_: True,
        ),
    )
    monkeypatch.setitem(sys.modules, "extractors", SimpleNamespace(EXTENSIONS=[".txt"]))
    monkeypatch.setitem(sys.modules, "core", SimpleNamespace())
    from ui import Window

    w = Window(Store(tmp_path))
    w.show()
    app.processEvents()
    yield w
    w.close()
    app.processEvents()


def wait(condition):
    deadline = time.monotonic() + 3
    while not condition():
        assert time.monotonic() < deadline
        QTest.qWait(10)
        time.sleep(0.005)


def test_prefs(window):
    w = window
    w.speed.setValue(1.25)
    w.language.click()
    assert w.lang == "en"
    w.theme.click()
    assert w.dark
    w.save()
    other = type(w)(w.store)
    assert other.options()["speed"] == 1.25 and other.dark and other.lang == "en"
    other.close()
    m = QMimeData()
    m.setText("Nuevo texto")
    w.ingest(m)
    assert w.current()["detail"] == "Nuevo texto"


def test_voice(window):
    w = window
    calls = []
    w.voices.installed = lambda *_: bool(calls)
    w.voices.download = lambda *a: calls.append(a)
    w.voice_state()
    w.install.click()
    wait(lambda: not w.worker)
    assert calls == [(w.store.root, "v")]
    w.core.preview = lambda root, options: root / "demo.wav"
    w.play = lambda p: calls.append(p)
    w.preview.click()
    wait(lambda: not w.worker)
    assert calls[-1] == w.store.root / "demo.wav"


def test_review(window):
    w = window
    w.add_paths(["book.txt"])
    w.store.prepare = lambda k: w.store.row(k).update(
        book=dict(
            title="Book",
            author="",
            lang="es",
            warnings=[],
            cover=None,
            chapters=[dict(title="One", text="uno")],
        )
    )
    w.store.edit = lambda k, b: w.store.row(k).update(book=b)
    w.review.click()
    wait(lambda: hasattr(w, "editor"))
    d = w.editor
    d.title.setText("New")
    d.text.setPlainText("dos")
    d.commit()
    wait(lambda: not w.worker)
    assert (
        w.store.data[0]["book"]["chapters"][0]["text"] == "dos"
        and w.store.data[0]["book"]["title"] == "New"
    )


def test_queue(window):
    w = window
    m = QMimeData()
    m.setUrls(
        [QUrl.fromLocalFile(str(w.store.root / name)) for name in ["a.txt", "b.txt"]]
    )
    w.ingest(m)
    assert w.table.rowCount() == 2
    w.table.selectRow(1)
    w.up.click()
    assert w.store.data[0]["id"] == "b"
    w.start.click()
    wait(lambda: w.store.data[0]["status"] == "running")
    w.refresh()
    assert w.table.item(0, 4).text() == "01:00"
    w.pause.click()
    wait(lambda: w.store.data[0]["status"] == "paused" and not w.worker)
    assert len(w.store.calls) == 1
    w.start.click()
    wait(lambda: not w.worker)
    assert [x[0] for x in w.store.calls] == ["b", "b", "a"]
    assert all(t is not threading.main_thread() for _, _, t in w.store.calls)
    w.remove.click()
    assert w.table.rowCount() == 1


def test_light_refresh_and_progress(window):
    w = window
    w.store.summaries = w.store.rows
    w.store.rows = lambda: pytest.fail("decoded the entire library")
    w.add_paths(["chapter.txt"])
    w.store.data[0].update(progress=37, status="paused")
    w.refresh()
    assert w.progress.value() == 37
    w.start.click()
    wait(lambda: not w.worker)
    assert w.progress.value() == 100


def test_checkpoint_consent(window, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    w = window
    w.add_paths(["chapter.txt"])
    w.store.data[0].update(status="paused", progress=30, settings=w.options())
    w.refresh()
    questions = []

    def decline(*args):
        questions.append(args[2])
        return QMessageBox.No

    monkeypatch.setattr(QMessageBox, "question", decline)
    w.speed.setValue(1.5)
    w.start.click()
    wait(lambda: not w.worker)
    w.remove.click()
    assert len(questions) == 2
    assert not w.store.calls and w.store.data


def test_open_folder(window, monkeypatch):
    from PySide6.QtGui import QDesktopServices

    w = window
    w.add_paths(["a.txt"])
    w.store.data[0].update(output=str(w.store.root / "a.m4b"), status="done")
    w.refresh()
    urls = []
    monkeypatch.setattr(
        QDesktopServices, "openUrl", lambda url: urls.append(url) or True
    )
    w.open_folder.click()
    assert urls == [QUrl.fromLocalFile(str(w.store.root))]


def test_close_during_batch(window):
    w = window
    w.add_paths(["a.txt", "b.txt"])
    w.start.click()
    assert not w.close()
    wait(lambda: not w.worker)
    assert not w.isVisible() and not w.batch
    assert len(w.store.calls) == 1


def test_compact_keyboard(window):
    from PySide6.QtCore import Qt

    w = window
    w.add_paths(["a.txt", "b.txt"])
    # Native styles give the sidebar different minimum widths.
    w.table.setFixedWidth(550)
    w.resize(850, 600)
    QApplication.processEvents()
    assert w.table.isColumnHidden(4)
    w.table.setFocus()
    QTest.keyClick(w.table, Qt.Key_Up, Qt.AltModifier)
    wait(lambda: w.store.data[0]["id"] == "b")
    w.table.setFixedWidth(720)
    w.resize(1120, 740)
    QApplication.processEvents()
    assert not w.table.isColumnHidden(4)
