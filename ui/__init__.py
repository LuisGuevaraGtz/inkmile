from pathlib import Path
from threading import Event
from PySide6.QtCore import Qt, QUrl, QThread, QTimer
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
)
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
        self.resize(1080, 680)
        self.build()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.setInterval(650)

    def t(self, es, en):
        return es if self.lang == "es" else en

    def build(self):
        t = self.t
        body = QWidget()
        self.setCentralWidget(body)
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
        main.addLayout(split, 1)
        left = QVBoxLayout()
        split.addLayout(left, 1)
        self.count = QLabel()
        self.count.setObjectName("heading")
        line(
            left,
            self.count,
            None,
            button(
                t("Pegar", "Paste"),
                lambda: self.ingest(QApplication.clipboard().mimeData()),
            ),
            button(t("＋ Añadir", "＋ Add files"), self.browse),
        )
        self.table = q = QTableWidget(0, 5)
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
        q.verticalHeader().hide()
        q.verticalHeader().setDefaultSectionSize(46)
        q.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        q.setSelectionBehavior(QAbstractItemView.SelectRows)
        q.setSelectionMode(QAbstractItemView.SingleSelection)
        q.setEditTriggers(QAbstractItemView.NoEditTriggers)
        q.setShowGrid(False)
        for i, width in enumerate([115, 100, 85, 85], 1):
            q.setColumnWidth(i, width)
        self.empty = QLabel(
            t("Suelta documentos aquí", "Drop documents here")
            + "\n\n"
            + "   ·   ".join(x[1:].upper() for x in self.extensions)
        )
        self.empty.setObjectName("empty")
        self.empty.setAlignment(Qt.AlignCenter)
        self.empty.setWordWrap(True)
        left.addWidget(self.empty, 1)
        self.detail = QLabel()
        self.detail.setTextFormat(Qt.PlainText)
        self.detail.setTextFormat(Qt.PlainText)
        self.detail.setMinimumWidth(0)
        self.detail.setTextInteractionFlags(Qt.TextSelectableByMouse)
        left.addWidget(self.detail)
        self.up = button("↑", lambda: self.change(-1))
        self.down = button("↓", lambda: self.change(1))
        self.remove = button(t("Quitar", "Remove"), lambda: self.change(0))
        self.retry = button(t("Reintentar", "Retry"), lambda: self.begin(True))
        self.open_file = button(t("Abrir", "Open"), self.open_output)
        self.review = button(t("Revisar", "Review"), self.prepare)
        self.actions = line(
            left,
            self.review,
            self.up,
            self.down,
            self.remove,
            None,
            self.retry,
            self.open_file,
        )
        self.start = button("", lambda: self.begin(False))
        self.start.setObjectName("primary")
        self.pause = button(t("Pausar", "Pause"), self.halt)
        self.note = QLabel()
        self.note.setTextFormat(Qt.PlainText)
        self.note.setTextFormat(Qt.PlainText)
        self.note.setMinimumWidth(0)
        line(main, self.note, None, self.pause, self.start)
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

    def refresh(self):
        q = self.table
        rows = self.store.rows()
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
        states = [
            self.table.item(i, 0).data(Qt.UserRole)["status"]
            for i in range(self.table.rowCount())
        ]
        self.start.setEnabled(
            idle and any(s in ("pending", "paused", "ready", "error") for s in states)
        )
        self.start.setText(
            self.t("Reanudar", "Resume")
            if "paused" in states
            else self.t("Convertir cola", "Convert queue")
        )
        text = (r["detail"] or r["output"] or r["path"]) if r else ""
        self.detail.setText(
            self.fontMetrics().elidedText(
                text, Qt.ElideMiddle, max(200, self.table.width() - 20)
            )
        )
        self.detail.setToolTip(text)

    def open_output(self):
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(self.current()["output"])):
            self.message(self.t("No se pudo abrir", "Could not open file"))

    def change(self, d):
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
        if self.worker:
            return
        if not self.local:
            self.message(self.t("Descarga una voz primero", "Download a voice first"))
            return
        self.save()
        self.settings = self.options()
        try:
            Path(self.settings["dest"]).mkdir(parents=True, exist_ok=True)
        except OSError as e:
            self.message(str(e))
            return
        self.stop.clear()
        self.batch = (
            [self.current()["id"]]
            if single
            else [
                r["id"]
                for r in self.store.rows()
                if r["status"] in ("pending", "ready", "paused", "error")
            ]
        )
        self.advance()

    def advance(self, *args):
        if self.stop.is_set():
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
        if self.worker:
            return
        self.message(label)
        self.callback = callback
        self.worker = Task(fn)
        self.worker.finished.connect(self.finished)
        self.timer.start()
        self.worker.start()
        self.controls()

    def finished(self):
        task = self.worker
        task.wait()
        self.timer.stop()
        self.worker = None
        task.deleteLater()
        self.message(task.error or "")
        if self.closing:
            self.close()
            return
        if self.batch:
            self.batch.pop(0)
        self.refresh()
        if not task.error or self.callback == self.advance:
            self.callback(task.result)

    def closeEvent(self, event):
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

        book = next(r["book"] for r in self.store.rows() if r["id"] == key)
        if book:
            self.editor = Editor(self, key, book)
            self.editor.open()
