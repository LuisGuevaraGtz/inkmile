from pathlib import Path
from threading import Event
from PySide6.QtCore import Qt, QUrl, QThread, QTimer, Slot
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QPushButton,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QHBoxLayout,
    QHeaderView,
    QAbstractItemView,
    QFileDialog,
    QApplication,
    QScrollArea,
    QFrame,
    QProgressBar,
    QMessageBox,
    QSizePolicy,
)
from . import style
from .settings import Settings


class Task(QThread):
    def __init__(self, fn):
        super().__init__()
        self.fn = fn
        self.error = None
        self.result = None

    def run(self):
        try:
            self.result = self.fn()
        except Exception as e:
            self.error = str(e) or type(e).__name__


def clock(seconds):
    m, s = divmod(int(seconds), 60)
    h, m = divmod(m, 60)
    return (f"{h}:" if h else "") + f"{m:02}:{s:02}"


def button(text, slot):
    b = QPushButton(text)
    b.clicked.connect(slot)
    b.setCursor(Qt.PointingHandCursor)
    return b


def line(parent, *widgets):
    row = QHBoxLayout()
    parent.addLayout(row)
    for w in widgets:
        if w is None:
            row.addStretch()
        else:
            row.addWidget(w)
    return row


class QueueTable(QTableWidget):
    def resizeEvent(self, event):
        super().resizeEvent(event)
        width = self.viewport().width()
        self.setColumnHidden(4, width < 590)
        self.setColumnHidden(3, width < 500)


class Window(Settings, QMainWindow):
    def __init__(self, store):
        super().__init__()
        import voices
        import extractors
        import core

        self.voices = voices
        self.core = core
        self.extensions = sorted(extractors.EXTENSIONS)
        self.store = store
        self.worker = None
        self.batch = []
        self.stop = Event()
        self.closing = False
        self.load()
        self.setWindowTitle("FoliVoz")
        self.setAcceptDrops(True)
        self.resize(1120, 740)
        self.build()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.setInterval(650)

    def t(self, es, en):
        return es if self.lang == "es" else en

    def style_ui(self):
        style.style_ui(self)

    def build(self):
        t = self.t
        body = QWidget()
        body.setObjectName("canvas")
        scroll = QScrollArea()
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setWidget(body)
        self.setCentralWidget(scroll)
        main = QVBoxLayout(body)
        main.setContentsMargins(24, 20, 24, 20)
        main.setSpacing(16)
        logo = QLabel("FoliVoz")
        logo.setObjectName("brand")
        header = line(
            main,
            logo,
            QLabel("  /  " + t("Estudio de audiolibros", "Audiobook studio")),
            None,
        )
        split = QHBoxLayout()
        split.setSpacing(20)
        main.addLayout(split, 1)
        left = QVBoxLayout()
        split.addLayout(left, 1)
        self.count = QLabel()
        self.count.setObjectName("heading")
        self.paste = button(
            t("Pegar", "Paste"),
            lambda: self.ingest(QApplication.clipboard().mimeData()),
        )
        self.add = button(t("+ Añadir archivos", "+ Add files"), self.browse)
        self.add.setObjectName("add")
        line(left, self.count, None, self.paste, self.add)
        self.table = q = QueueTable(0, 5)
        left.addWidget(q, 1)
        q.setHorizontalHeaderLabels(
            [
                t("Documento", "Document"),
                t("Estado", "Status"),
                t("Progreso", "Progress"),
                t("Tiempo", "Elapsed"),
                "ETA",
            ]
        )
        q.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        q.verticalHeader().hide()
        q.verticalHeader().setDefaultSectionSize(46)
        q.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        q.setSelectionBehavior(QAbstractItemView.SelectRows)
        q.setSelectionMode(QAbstractItemView.SingleSelection)
        q.setEditTriggers(QAbstractItemView.NoEditTriggers)
        q.setShowGrid(False)
        for i, width in enumerate([115, 100, 85, 85], 1):
            q.setColumnWidth(i, width)
        q.setAccessibleName(t("Cola de conversión", "Conversion queue"))
        q.setMinimumSize(340, 160)
        self.empty = QFrame()
        self.empty.setObjectName("empty")
        guide = QVBoxLayout(self.empty)
        guide.addStretch()
        for name, text in [
            ("emptyTitle", t("Suelta documentos aquí", "Drop documents here")),
            (
                "guide",
                t(
                    "Añade archivos o pega texto. Revisa los capítulos y elige una voz para crear un audiolibro M4B.",
                    "Add files or paste text. Review chapters and choose a voice to create an M4B audiobook.",
                ),
            ),
            ("hint", "   ·   ".join(x[1:].upper() for x in self.extensions)),
        ]:
            label = QLabel(text)
            label.setObjectName(name)
            label.setAlignment(Qt.AlignCenter)
            label.setWordWrap(True)
            guide.addWidget(label)
        guide.addStretch()
        left.addWidget(self.empty, 1)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setAccessibleName(t("Progreso del libro", "Book progress"))
        left.addWidget(self.progress)
        self.detail = QLabel()
        self.detail.setTextFormat(Qt.PlainText)
        self.detail.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.detail.setTextInteractionFlags(
            Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard
        )
        left.addWidget(self.detail)
        self.up = button("↑", lambda: self.change(-1))
        self.down = button("↓", lambda: self.change(1))
        self.remove = button(t("Quitar", "Remove"), lambda: self.change(0))
        self.retry = button(t("Reintentar", "Retry"), lambda: self.begin(True))
        self.open_file = button(t("Abrir", "Open"), self.open_output)
        self.review = button(t("Revisar", "Review"), self.prepare)
        self.open_folder = button(t("Carpeta", "Folder"), self.open_directory)
        self.actions = line(
            left,
            self.review,
            self.up,
            self.down,
            self.remove,
            None,
            self.retry,
            self.open_file,
            self.open_folder,
        )
        self.start = button("", lambda: self.begin(False))
        self.start.setObjectName("primary")
        self.pause = button(t("Pausar", "Pause"), self.halt)
        self.note = QLabel()
        self.note.setTextFormat(Qt.PlainText)
        self.note.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.note.setTextInteractionFlags(
            Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard
        )
        line(main, self.note, self.pause, self.start).setStretch(0, 1)
        for control, key, title in [
            (self.add, "Ctrl+O", self.add.text()),
            (self.paste, "Ctrl+Shift+V", self.paste.text()),
            (self.up, "Alt+Up", t("Mover arriba", "Move up")),
            (self.down, "Alt+Down", t("Mover abajo", "Move down")),
            (self.review, "Ctrl+R", self.review.text()),
            (self.remove, "Ctrl+Delete", self.remove.text()),
            (self.pause, "Ctrl+P", self.pause.text()),
            (
                self.open_folder,
                "Ctrl+Shift+O",
                t("Abrir carpeta de salida", "Open output folder"),
            ),
        ]:
            control.setAccessibleName(title)
            control.setShortcut(key)
            control.setToolTip(f"{title}  ({key})")
        self.panel(header, split)
        q.itemSelectionChanged.connect(self.controls)
        self.refresh()

    def browse(self):
        self.add_paths(
            QFileDialog.getOpenFileNames(
                self,
                "FoliVoz",
                "",
                "Documents (" + " ".join("*" + x for x in self.extensions) + ")",
            )[0]
        )

    def dragEnterEvent(self, event):
        mime = event.mimeData()
        if event.possibleActions() & Qt.CopyAction and (
            mime.hasUrls() or mime.hasText()
        ):
            event.setDropAction(Qt.CopyAction)
            event.accept()
        else:
            event.ignore()

    def dropEvent(self, event):
        if event.possibleActions() & Qt.CopyAction and self.ingest(event.mimeData()):
            event.setDropAction(Qt.CopyAction)
            event.accept()
        else:
            event.ignore()

    def ingest(self, mime):
        if mime and mime.hasUrls():
            return self.add_paths(
                [u.toLocalFile() for u in mime.urls() if u.isLocalFile()]
            )
        return self.paste_text(mime)

    def add_paths(self, paths):
        count = self.table.rowCount()
        for p in paths:
            try:
                if Path(p).suffix.lower() not in self.extensions:
                    raise ValueError(
                        self.t("Formato no compatible", "Unsupported format") + ": " + p
                    )
                self.store.add(p)
            except Exception as e:
                self.message(str(e))
        self.refresh()
        self.table.selectRow(self.table.rowCount() - 1)
        return self.table.rowCount() > count

    def message(self, text):
        self.note.setToolTip(text)
        self.note.setText(self.fontMetrics().elidedText(text, Qt.ElideRight, 530))

    def current(self):
        item = self.table.item(self.table.currentRow(), 0)
        if item:
            return item.data(Qt.UserRole)

    def summaries(self):
        read = getattr(self.store, "summaries", None)
        return read() if read else self.store.rows()

    def refresh(self):
        q = self.table
        rows = self.summaries()
        self.states = {r["status"] for r in rows}
        self.active = next(
            (r for r in rows if self.batch and r["id"] == self.batch[0]), None
        )
        q.blockSignals(True)
        q.setRowCount(len(rows))
        q.setVisible(bool(rows))
        self.empty.setVisible(not rows)
        self.count.setText(self.t("Cola", "Queue") + f"   ·   {len(rows)}")
        states = dict(
            zip(
                "pending extracting ready running finishing paused done error".split(),
                self.t(
                    "Pendiente Leyendo Listo Narrando Finalizando Pausado Completado Error",
                    "Pending Reading Ready Narrating Finishing Paused Done Error",
                ).split(),
            )
        )
        for i, r in enumerate(rows):
            p = r["progress"]
            elapsed = r["elapsed"]
            eta = clock(elapsed * (100 - p) / p) if 0 < p < 100 and elapsed else "—"
            for j, text in enumerate(
                [
                    (r["book"] or {}).get("title") or Path(r["path"]).name,
                    states.get(r["status"], r["status"]),
                    f"{p}%",
                    clock(elapsed),
                    eta,
                ]
            ):
                item = q.item(i, j)
                if not item:
                    item = QTableWidgetItem()
                    q.setItem(i, j, item)
                item.setText(text)
                if not j:
                    item.setData(Qt.UserRole, r)
                    item.setToolTip(r["path"])
        if rows and q.currentRow() < 0:
            q.selectRow(0)
        q.blockSignals(False)
        self.controls()

    def controls(self):
        r = self.current()
        idle = not self.worker
        self.side.setEnabled(idle)
        self.language.setEnabled(idle)
        ok = bool(r and idle)
        i = self.table.currentRow()
        self.review.setEnabled(ok)
        self.up.setEnabled(ok and i > 0)
        self.down.setEnabled(ok and i + 1 < self.table.rowCount())
        self.remove.setEnabled(ok)
        self.retry.setEnabled(ok and r["status"] in ("error", "paused"))
        self.open_file.setEnabled(bool(r and r["output"]))
        self.pause.setEnabled(
            bool(self.worker and self.batch and not self.stop.is_set())
        )
        states = self.states
        active = self.active or r
        self.progress.setVisible(bool(active))
        self.progress.setValue(int(active["progress"]) if active else 0)
        self.open_folder.setEnabled(bool(r and r["output"]))
        for control in (self.up, self.down, self.review, self.remove, self.detail):
            control.setVisible(bool(r))
        self.open_folder.setVisible(bool(r and r["output"]))
        self.open_file.setVisible(bool(r and r["output"]))
        self.retry.setVisible(bool(r and r["status"] in ("paused", "error")))
        self.pause.setVisible(bool(self.batch and self.worker))
        self.start.setEnabled(
            idle and any(s in ("pending", "paused", "ready", "error") for s in states)
        )
        self.start.setText(
            self.t("Reanudar", "Resume")
            if "paused" in states
            else self.t("Convertir cola", "Convert queue")
        )
        self.start.setShortcut("Ctrl+Return")
        self.start.setToolTip(self.start.text() + "  (Ctrl+Enter)")
        text = (r["detail"] or r["output"] or r["path"]) if r else ""
        if r and r["status"] == "error":
            text = (
                self.t("Revisa el archivo y reintenta: ", "Check the file and retry: ")
                + text
            )
        self.detail.setText(
            self.fontMetrics().elidedText(
                text, Qt.ElideMiddle, max(200, self.table.width() - 20)
            )
        )
        self.detail.setToolTip(text)

    def open_output(self):
        self._open(False)

    def open_directory(self):
        self._open(True)

    def _open(self, folder):
        r = self.current()
        if not r or not r["output"]:
            return
        path = Path(r["output"]).absolute()
        if folder:
            path = path.parent
        if not path.exists() or not QDesktopServices.openUrl(
            QUrl.fromLocalFile(str(path))
        ):
            self.message(
                self.t(
                    "Comprueba la ruta y los permisos: ",
                    "Check the path and permissions: ",
                )
                + str(path)
            )

    def confirm(self, text):
        return (
            QMessageBox.question(
                self, "FoliVoz", text, QMessageBox.Yes | QMessageBox.No, QMessageBox.No
            )
            == QMessageBox.Yes
        )

    def change(self, d):
        r = self.current()
        if self.worker or not r:
            return
        if (
            not d
            and r["status"] == "paused"
            and not self.confirm(
                self.t(
                    "Se perderá el audio parcial. ¿Quitar el libro en pausa?",
                    "Removing this paused book discards partial audio. Remove it?",
                )
            )
        ):
            return
        i = self.table.currentRow()
        key = self.current()["id"]
        try:
            if d:
                self.store.move(key, d)
            else:
                self.store.remove(key)
            self.refresh()
            self.table.selectRow(min(i + d, self.table.rowCount() - 1))
        except Exception as e:
            self.message(str(e))

    def begin(self, single):
        if self.worker or self.closing:
            return
        if not self.local and not self.auto_voice.isChecked():
            self.message(self.t("Descarga una voz primero", "Download a voice first"))
            return
        self.settings = self.options()
        rows = [self.current()] if single else self.summaries()
        jobs = [
            r
            for r in rows
            if r and r["status"] in ("pending", "ready", "paused", "error")
        ]
        if not jobs:
            return
        invalidated = any(
            r["status"] == "paused"
            and any(
                value != self.settings.get(k)
                for k, value in (r.get("settings") or {}).items()
                if k
                in ("voice", "speed", "rules", "auto_voice", "paragraph", "chapter")
            )
            for r in jobs
        )
        if invalidated and not self.confirm(
            self.t(
                "Los ajustes cambiaron. Puede ser necesario volver a narrar partes ya guardadas. ¿Continuar?",
                "Settings changed. Saved audio may need to be generated again. Continue?",
            )
        ):
            return
        if not self.settings["dest"]:
            self.message(
                self.t("Elige una carpeta de salida", "Choose an output folder")
            )
            self.dest.setFocus()
            return
        self.save()
        try:
            Path(self.settings["dest"]).mkdir(parents=True, exist_ok=True)
        except OSError as e:
            self.message(
                self.t("Elige otra carpeta: ", "Choose another output folder: ")
                + str(e)
            )
            return
        self.stop.clear()
        self.batch = [r["id"] for r in jobs]
        self.advance()

    def advance(self, *args):
        if self.stop.is_set() or self.closing:
            self.batch.clear()
        if self.batch:
            key = self.batch[0]
            self.work(
                lambda: self.store.run(key, self.settings, self.stop),
                self.advance,
                self.t("Convirtiendo", "Converting") + f"  ·  {len(self.batch)}",
            )

    def halt(self):
        self.stop.set()
        self.controls()
        self.message(self.t("Pausando…", "Pausing…"))

    def work(self, fn, callback, label):
        if self.worker or self.closing:
            return
        self.message(label)
        self.callback = callback
        self.worker = Task(fn)
        self.worker.finished.connect(self.finished, Qt.QueuedConnection)
        if self.batch or callback == self.advance:
            self.timer.start()
        self.worker.start()
        self.controls()

    @Slot()
    def finished(self):
        task = self.worker
        if task is None or self.sender() is not task:
            return
        callback = self.callback
        task.wait()
        self.timer.stop()
        self.worker = None
        task.deleteLater()
        self.message(
            (
                self.t("Revisa los ajustes y reintenta: ", "Check settings and retry: ")
                + task.error
            )
            if task.error
            else ""
        )
        if self.closing:
            self.batch.clear()
            self.close()
            return
        if self.batch:
            self.batch.pop(0)
        if self.stop.is_set():
            self.batch.clear()
        self.refresh()
        if not task.error or callback == self.advance:
            try:
                callback(task.result)
            except Exception as exc:
                self.message(str(exc))

    def closeEvent(self, event):
        self.stop_preview()
        if self.worker:
            self.closing = True
            self.halt()
            event.ignore()
            return
        self.save()
        self.timer.stop()
        event.accept()

    def prepare(self):
        key = self.current()["id"]
        self.work(
            lambda: self.store.prepare(key),
            lambda _: self.show_book(key),
            self.t("Leyendo…", "Reading…"),
        )

    def show_book(self, key):
        from .review import Editor

        if hasattr(self.store, "get"):
            book = self.store.get(key)["book"]
        else:
            book = next(r["book"] for r in self.store.rows() if r["id"] == key)
        if book:
            self.editor = Editor(self, key, book)
            self.editor.open()
