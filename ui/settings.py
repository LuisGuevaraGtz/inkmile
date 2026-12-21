import json
from uuid import uuid4
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import (
    QComboBox,
    QLabel,
    QLineEdit,
    QFrame,
    QVBoxLayout,
    QDoubleSpinBox,
    QSpinBox,
    QCheckBox,
    QDialog,
    QFormLayout,
    QPlainTextEdit,
    QMessageBox,
    QFileDialog,
)


class Settings:
    def load(self):
        self.path = self.store.root / "preferences.json"
        try:
            self.prefs = json.loads(self.path.read_text("utf8"))
        except (ValueError, OSError):
            self.prefs = {}
        self.lang = self.prefs.get("lang", "es")
        self.dark = self.prefs.get("dark", False)
        self.player = None

    def options(self):
        p = self.prefs
        return dict(
            voice=self.voice.currentData(),
            speed=self.speed.value(),
            dest=self.dest.text().strip(),
            kbps=int(self.rate.currentText()),
            normalize=self.norm.isChecked(),
            paragraph=p.get("paragraph", 350),
            chapter=p.get("chapter", 1200),
            threads=p.get("threads", 2),
            rules=p.get("rules", {}),
        )

    def save(self):
        self.prefs.update(self.options(), dark=self.dark, lang=self.lang)
        try:
            temp = self.path.with_suffix(".tmp")
            temp.write_text(json.dumps(self.prefs), "utf8")
            temp.replace(self.path)
        except OSError as e:
            self.message(str(e))

    def translate(self):
        self.lang = self.t("en", "es")
        self.save()
        self.build()

    def panel(self, header, split):
        from . import button, line

        t = self.t
        p = self.prefs
        self.language = button(t("English", "Español"), self.translate)
        header.addWidget(self.language)
        self.theme = button("", self.switch)
        header.addWidget(self.theme)
        self.side = QFrame()
        self.side.setObjectName("side")
        self.side.setFixedWidth(310)
        split.addWidget(self.side)
        v = QVBoxLayout(self.side)
        v.setContentsMargins(18, 18, 18, 18)
        v.setSpacing(10)
        title = QLabel(t("Narración", "Narration"))
        title.setObjectName("heading")
        v.addWidget(title)
        self.voice = QComboBox()
        v.addWidget(self.voice)
        for k, m in self.voices.CATALOG.items():
            self.voice.addItem(m["lang"].upper() + "   ·   " + m["label"], k)
        self.voice.setCurrentIndex(max(0, self.voice.findData(p.get("voice", ""))))
        self.voice.currentIndexChanged.connect(self.voice_state)
        self.avail = QLabel()
        v.addWidget(self.avail)
        self.install = button("", self.manage)
        self.preview = button(t("Escuchar", "Preview"), self.sample)
        line(v, self.install, self.preview)
        self.speed = QDoubleSpinBox()
        self.speed.setRange(0.5, 2)
        self.speed.setSingleStep(0.05)
        self.speed.setValue(p.get("speed", 1))
        self.speed.setSuffix(" ×")
        line(v, QLabel(t("Velocidad", "Speed")), None, self.speed)
        self.rate = QComboBox()
        self.rate.addItems(["48", "64", "96"])
        self.rate.setCurrentText(str(p.get("kbps", 64)))
        line(v, QLabel("M4B  ·  AAC  /  kbps"), None, self.rate)
        self.norm = QCheckBox(t("Normalizar volumen", "Normalize volume"))
        self.norm.setChecked(p.get("normalize", True))
        v.addWidget(self.norm)
        v.addStretch()
        v.addWidget(QLabel(t("Carpeta de salida", "Output folder")))
        self.dest = QLineEdit(p.get("dest", str(self.store.root / "M4B")))
        line(v, self.dest, button("…", self.folder))
        v.addWidget(button(t("Opciones avanzadas", "Advanced settings"), self.advanced))
        self.voice_state()
        self.style_ui()

    def folder(self):
        d = QFileDialog.getExistingDirectory(self, "M4B", self.dest.text())
        if d:
            self.dest.setText(d)

    def voice_state(self):
        k = self.voice.currentData()
        m = self.voices.CATALOG.get(k, {})
        try:
            self.local = bool(k and self.voices.installed(self.store.root, k))
        except Exception as e:
            self.local = False
            self.message(str(e))
        self.avail.setText(
            (
                self.t("Instalada", "Installed")
                if self.local
                else self.t("Sin instalar", "Not installed")
            )
            + f"   ·   {m.get('mb', 0)} MB"
        )
        self.install.setText(
            self.t("Eliminar", "Delete")
            if self.local
            else self.t("Descargar", "Download")
        )
        self.install.setEnabled(bool(k))
        self.preview.setEnabled(self.local)

    def manage(self):
        k = self.voice.currentData()
        if (
            self.local
            and QMessageBox.question(
                self, "FoliVoz", self.t("¿Eliminar voz?", "Delete voice?")
            )
            != QMessageBox.Yes
        ):
            return
        fn = self.voices.remove if self.local else self.voices.download
        self.work(
            lambda: fn(self.store.root, k),
            lambda _: self.voice_state(),
            self.install.text() + "…",
        )

    def sample(self):
        opt = self.options()
        if self.player:
            self.player.stop()
            self.player.setSource(QUrl())
        self.work(
            lambda: self.core.preview(self.store.root, opt),
            self.play,
            self.t("Preparando muestra…", "Preparing sample…"),
        )

    def play(self, path):
        try:
            from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer

            if not self.player:
                self.player = QMediaPlayer(self)
                self.audio = QAudioOutput(self)
                self.player.setAudioOutput(self.audio)
                self.player.errorOccurred.connect(lambda e, msg: self.message(msg))
            self.player.setSource(QUrl.fromLocalFile(str(path)))
            self.player.play()
        except Exception as e:
            self.message(str(e))

    def advanced(self):
        from . import button, line

        t = self.t
        d = QDialog(self)
        d.setWindowTitle(t("Opciones avanzadas", "Advanced settings"))
        v = QVBoxLayout(d)
        form = QFormLayout()
        v.addLayout(form)
        boxes = {}
        opts = self.options()
        for key, label in [
            ("paragraph", t("Párrafos", "Paragraphs")),
            ("chapter", t("Capítulos", "Chapters")),
            ("threads", t("Hilos", "Threads")),
        ]:
            b = QSpinBox()
            b.setRange(1, 32) if key == "threads" else b.setRange(0, 10000)
            b.setValue(opts[key])
            form.addRow(label + ("" if key == "threads" else " (ms)"), b)
            boxes[key] = b
        v.addWidget(
            QLabel(
                t(
                    "Pronunciación · una regla por línea: palabra=reemplazo",
                    "Pronunciation · one rule per line: word=replacement",
                )
            )
        )
        rules = QPlainTextEdit(
            "\n".join(f"{k}={val}" for k, val in opts["rules"].items())
        )
        v.addWidget(rules)
        line(
            v,
            None,
            button(t("Cancelar", "Cancel"), d.reject),
            button(t("Guardar", "Save"), d.accept),
        )
        while d.exec():
            entries = [
                [s.strip() for s in entry.split("=", 1)]
                for entry in rules.toPlainText().splitlines()
                if entry.strip()
            ]
            if any(len(x) != 2 or not x[0] for x in entries):
                QMessageBox.warning(
                    d, "FoliVoz", t("Usa palabra=reemplazo", "Use word=replacement")
                )
                continue
            self.prefs.update(
                {k: b.value() for k, b in boxes.items()}, rules=dict(entries)
            )
            self.save()
            break

    def paste_text(self, mime):
        if not mime or not mime.text().strip():
            return
        try:
            self.store.paste(
                mime.text(), self.t("Texto", "Text") + "-" + uuid4().hex[:8]
            )
            self.refresh()
            self.table.selectRow(self.table.rowCount() - 1)
            return True
        except Exception as e:
            self.message(str(e))
            return False

    def switch(self):
        self.dark = not self.dark
        self.style_ui()
        self.save()

    def style_ui(self):
        self.theme.setText(
            self.t("Claro", "Light") if self.dark else self.t("Oscuro", "Dark")
        )
        bg, card, ink, border, hover, accent = (
            ("#101920", "#192630", "#edf7fa", "#364957", "#254753", "#68e5cf")
            if self.dark
            else ("#f1f5f6", "#ffffff", "#142f39", "#d5e1e4", "#d7f3ef", "#007868")
        )
        self.setStyleSheet(
            f"""QMainWindow,QDialog,QMessageBox{{background:{bg}}} QWidget{{color:{ink};font-size:14px;selection-background-color:#087468;selection-color:white}} #side,QTableWidget,#empty,QListWidget,QPlainTextEdit,QComboBox,QLineEdit,QSpinBox,QDoubleSpinBox,QPushButton,QComboBox QAbstractItemView{{background:{card};border:1px solid {border};border-radius:8px;padding:7px}} #brand{{font-size:28px;font-weight:bold;color:{accent}}} #heading{{font-size:19px;font-weight:bold}} #empty{{color:{accent};border:2px dashed {border};font-size:16px;padding:24px}} QPushButton{{padding:8px 12px;font-weight:600}} QPushButton:hover,QPushButton:focus{{background:{hover};border-color:{accent}}} QPushButton:disabled{{color:#83939a;background:{bg}}} #primary:enabled{{background:#00776b;color:white;padding:12px 25px}} #primary:hover{{background:#006055}} QHeaderView::section{{background:{bg};color:{ink};padding:8px;border:none;font-weight:bold}} QTableWidget::item{{padding:5px;border-bottom:1px solid {border}}} QTableWidget::item:selected{{background:{hover};color:{ink}}}"""
        )
