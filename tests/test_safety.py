from pathlib import Path
from PySide6.QtCore import Qt, QMimeData, QPointF
from PySide6.QtGui import QDropEvent
from PySide6.QtWidgets import QApplication
import core
import ui


def test_drop_and_clipboard(tmp_path):
    app = QApplication.instance() or QApplication([])
    w = ui.Window(core.Store(tmp_path))
    mime = QMimeData()
    mime.setText("Prueba de privacidad")

    def drop(actions):
        event = QDropEvent(QPointF(4, 4), actions, mime, Qt.LeftButton, Qt.NoModifier)
        w.dropEvent(event)
        return event

    assert not drop(Qt.MoveAction).isAccepted()
    assert drop(Qt.CopyAction | Qt.MoveAction).dropAction() == Qt.CopyAction
    (row,) = w.store.rows()
    assert w.store.prepare(row["id"])["chapters"][0]["text"] == mime.text()
    w.store.remove(row["id"])
    assert not list(tmp_path.rglob("*.txt"))
    w.close()
    app.processEvents()


def test_no_unowned_deletion():
    assert "[InstallDelete]" not in Path("distribution/windows.iss").read_text()


def test_unavailable_links(tmp_path, monkeypatch):
    import errno
    import os
    from mux import publish

    def unsupported(*args):
        raise OSError(errno.EOPNOTSUPP, "unsupported")

    monkeypatch.setattr(os, "link", unsupported)
    source = tmp_path / "src"
    target = tmp_path / "out"
    source.write_bytes(b"ok")
    publish(source, target)
    assert target.read_bytes() == b"ok"
    source.write_bytes(b"new")
    import pytest

    with pytest.raises(FileExistsError):
        publish(source, target)
    assert target.read_bytes() == b"ok"
