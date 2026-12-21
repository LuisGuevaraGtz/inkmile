import core
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from ui import Window
from ui.review import Editor


def test_reversible_exclusion(tmp_path):
    app = QApplication.instance() or QApplication([])
    s = core.Store(tmp_path)
    key = s.paste("Chapter 1\nFirst\nChapter 2\nSecond", "Trial")
    w = Window(s)
    d = Editor(w, key, s.get(key)["book"])
    d.list.item(1).setCheckState(Qt.Unchecked)
    d.commit()
    book = s.get(key)["book"]
    assert len(book["chapters"]) == 1
    d = Editor(w, key, book)
    assert d.list.count() == 2 and d.list.item(1).checkState() == Qt.Unchecked
    d.list.item(1).setCheckState(Qt.Checked)
    d.commit()
    assert "Second" in s.get(key)["book"]["chapters"][1]["text"]
    w.close()
    app.processEvents()
