from copy import deepcopy
from pathlib import Path
from PySide6.QtGui import QPixmap
from PySide6.QtCore import Qt, QSignalBlocker, QTimer
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QComboBox,
    QLineEdit,
    QFileDialog,
    QListWidget,
    QPlainTextEdit,
    QMessageBox,
)
from . import button, line


class Editor(QDialog):
    def __init__(self, parent, key, book):
        super().__init__(parent)
        self.key = key
        self.book = deepcopy(book)
        self.chapters = self.book["chapters"]
        self.t = t = parent.t
        self.setWindowTitle(t("Revisar libro", "Review book"))
        self.resize(780, 550)
        v = QVBoxLayout(self)
        self.title = QLineEdit(book["title"])
        self.author = QLineEdit(book["author"])
        self.lang = QComboBox()
        self.lang.addItems(["", "es", "en"])
        self.lang.setCurrentText(book["lang"])
        line(
            v,
            QLabel(t("Título", "Title")),
            self.title,
            QLabel(t("Autor", "Author")),
            self.author,
            self.lang,
        )
        self.image = QLabel()
        self.cover(book["cover"])
        line(
            v,
            self.image,
            button(t("Portada…", "Cover…"), self.pick),
            button(t("Sin portada", "Clear cover"), lambda: self.cover(None)),
            None,
        )
        warnings = QLabel(" · ".join(book["warnings"]))
        warnings.setWordWrap(True)
        warnings.setTextFormat(Qt.PlainText)
        v.addWidget(warnings)
        self.estimate = QLabel()
        line(
            v,
            QLabel(
                t(
                    "Se guardan solo los capítulos marcados",
                    "Only checked chapters will be saved",
                )
            ),
            None,
            self.estimate,
        )
        self.excluded = set()
        for index, chapter in self.book.pop("omitted", []):
            self.chapters.insert(index, chapter)
            self.excluded.add(id(chapter))
        self.opts = parent.options()
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.update_estimate)
        h = QHBoxLayout()
        v.addLayout(h, 1)
        self.list = QListWidget()
        h.addWidget(self.list, 1)
        right = QVBoxLayout()
        h.addLayout(right, 2)
        self.heading = QLineEdit()
        self.text = QPlainTextEdit()
        right.addWidget(self.heading)
        right.addWidget(self.text)
        self.index = -1
        self.list.currentRowChanged.connect(self.choose)
        self.list.itemChanged.connect(self.check)
        self.text.textChanged.connect(lambda: self.timer.start(200))
        self.populate(0)
        line(
            v,
            button("+", lambda: self.modify("add")),
            button("−", lambda: self.modify("delete")),
            button("↑", lambda: self.modify(-1)),
            button("↓", lambda: self.modify(1)),
            button(t("Dividir aquí", "Split here"), lambda: self.modify("split")),
            None,
            button(t("Cancelar", "Cancel"), self.reject),
            button(t("Guardar", "Save"), self.commit),
        )

    def cover(self, data):
        pix = QPixmap()
        if data and pix.loadFromData(data):
            self.image.setPixmap(
                pix.scaled(72, 82, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            )
        else:
            self.image.clear()
        self.book["cover"] = data

    def pick(self):
        path = QFileDialog.getOpenFileName(
            self, "InkMile", "", "PNG / JPEG (*.jpg *.jpeg *.png)"
        )[0]
        if path:
            try:
                data = Path(path).read_bytes()
                if not QPixmap().loadFromData(data):
                    raise ValueError(self.t("Imagen inválida", "Invalid image"))
                self.cover(data)
            except Exception as e:
                QMessageBox.warning(self, "InkMile", str(e))

    def check(self, item):
        key = id(self.chapters[self.list.row(item)])
        if item.checkState() == Qt.Checked:
            self.excluded.discard(key)
        else:
            self.excluded.add(key)
        self.update_estimate()

    def update_estimate(self):
        if self.index >= 0:
            self.words[self.index] = len(self.text.toPlainText().split())
        counts = [
            n for c, n in zip(self.chapters, self.words) if id(c) not in self.excluded
        ]
        words = sum(counts)
        seconds = round(
            words * 60 / (150 * self.opts["speed"])
            + len(counts) * self.opts["chapter"] / 1000
        )
        mb = seconds * self.opts["kbps"] / 8000
        self.estimate.setText(
            f"{words} {self.t('palabras', 'words')}  ·  ≈ {seconds // 60}:{seconds % 60:02d} min  ·  {mb:.2f} MB"
        )

    def flush(self):
        if self.index >= 0:
            self.chapters[self.index].update(
                title=self.heading.text(), text=self.text.toPlainText()
            )
            self.words[self.index] = len(self.chapters[self.index]["text"].split())
            with QSignalBlocker(self.list):
                self.list.item(self.index).setText(self.heading.text())

    def choose(self, i):
        self.flush()
        self.index = i
        if i >= 0:
            self.heading.setText(self.chapters[i]["title"])
            self.text.setPlainText(self.chapters[i]["text"])

    def populate(self, i):
        self.index = -1
        self.words = [len(c["text"].split()) for c in self.chapters]
        with QSignalBlocker(self.list):
            self.list.clear()
            self.list.addItems([c["title"] for c in self.chapters])
            for j, c in enumerate(self.chapters):
                self.list.item(j).setCheckState(
                    Qt.Unchecked if id(c) in self.excluded else Qt.Checked
                )
        self.list.setCurrentRow(i)
        self.update_estimate()

    def modify(self, action):
        self.flush()
        i = self.index
        c = self.chapters
        if action == "add":
            i += 1
            c.insert(i, dict(title=self.t("Capítulo", "Chapter"), text=""))
        elif action == "split":
            if i < 0:
                return
            cursor = self.text.textCursor()
            cursor.clearSelection()
            cursor.movePosition(cursor.MoveOperation.Start, cursor.MoveMode.KeepAnchor)
            # Qt positions count UTF-16 units, not Python characters.
            cut = len(cursor.selectedText())
            text = c[i]["text"]
            left, right = text[:cut].rstrip(), text[cut:].lstrip()
            if not left.strip() or not right.strip():
                QMessageBox.information(
                    self,
                    "InkMile",
                    self.t(
                        "Coloca el cursor entre dos fragmentos de texto.",
                        "Place the cursor between two passages.",
                    ),
                )
                return
            c[i]["text"] = left
            new = dict(title=c[i]["title"] + " (2)", text=right)
            if id(c[i]) in self.excluded:
                self.excluded.add(id(new))
            i += 1
            c.insert(i, new)
        elif action == "delete":
            if len(c) <= 1:
                return
            self.excluded.discard(id(c.pop(i)))
            i = min(i, len(c) - 1)
        elif 0 <= i + action < len(c):
            c.insert(i + action, c.pop(i))
            i += action
        self.populate(i)

    def commit(self):
        self.flush()
        self.book.update(
            title=self.title.text(),
            author=self.author.text(),
            lang=self.lang.currentText(),
        )
        included = [c for c in self.chapters if id(c) not in self.excluded]
        if not included:
            QMessageBox.warning(
                self,
                "InkMile",
                self.t("Marca al menos un capítulo", "Check at least one chapter"),
            )
            return
        if any(not c["text"].strip() for c in included):
            QMessageBox.warning(
                self, "InkMile", self.t("Hay capítulos vacíos", "Empty chapters")
            )
            return
        try:
            omitted = [
                (j, c) for j, c in enumerate(self.chapters) if id(c) in self.excluded
            ]
            self.parent().store.edit(
                self.key, dict(self.book, chapters=included, omitted=omitted)
            )
        except Exception as e:
            QMessageBox.warning(self, "InkMile", str(e))
            return
        self.parent().refresh()
        self.accept()
