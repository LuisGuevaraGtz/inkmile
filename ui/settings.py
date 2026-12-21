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


def validated(data):
    if not isinstance(data, dict):
        return {}
    p = {
        k: data[k]
        for k in ("dark", "auto_voice", "normalize")
        if type(data.get(k)) is bool
    }
    if data.get("lang") in ("es", "en"):
        p["lang"] = data["lang"]
    for k in ("voice", "dest"):
        value = data.get(k)
        if isinstance(value, str) and value.strip() and value.isprintable():
            p[k] = value
    for k, choices in [
        ("kbps", (48, 64, 96)),
        ("threads", range(1, 33)),
        ("paragraph", range(10001)),
        ("chapter", range(10001)),
    ]:
        if type(data.get(k)) is int and data[k] in choices:
            p[k] = data[k]
    speed = data.get("speed")
    if type(speed) in (int, float) and 0.5 <= speed <= 2:
        p["speed"] = speed
    rules = data.get("rules")
    if isinstance(rules, dict):
        p["rules"] = {
            k: v
            for k, v in rules.items()
            if k.strip()
            and "=" not in k
            and k.isprintable()
            and isinstance(v, str)
            and v.isprintable()
        }
    return p


class Settings:
    def load(self):
        self.path = self.store.root / "preferences.json"
        try:
            self.prefs = validated(json.loads(self.path.read_text("utf8")))
        except (ValueError, OSError, RecursionError):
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
            threads=self.profile.currentData(),
            auto_voice=self.auto_voice.isChecked(),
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
        v.setContentsMargins(14, 14, 14, 14)
        v.setSpacing(6)
        title = QLabel(t("Narración", "Narration"))
        title.setObjectName("heading")
        v.addWidget(title)
        self.voice = QComboBox()
        v.addWidget(self.voice)
        for k, m in self.voices.CATALOG.items():
            name = {
                "es_MX-ald-medium": "Ald",
                "es_MX-claude-high": "Claude",
                "en_US-ljspeech-medium": "LJ",
                "en_US-joe-medium": "Joe",
            }.get(k, m["label"])
            language = {
                "es": t("Español · MX", "Spanish · MX"),
                "en": t("Inglés · EE. UU.", "English · US"),
            }.get(m["lang"], m["lang"].upper())
            self.voice.addItem(f"{name}   ·   {language}", k)
        self.voice.setCurrentIndex(max(0, self.voice.findData(p.get("voice", ""))))
        self.voice.currentIndexChanged.connect(self.voice_state)
        self.avail = QLabel()
        v.addWidget(self.avail)
        self.install = button("", self.manage)
        self.preview = button(t("Escuchar", "Preview"), self.sample)
        line(v, self.install, self.preview)
        self.preview.setToolTip(
            t(
                "Escucha el libro seleccionado con esta voz",
                "Hear the selected book with this voice",
            )
        )
        self.auto_voice = QCheckBox(
            t("Elegir voz según el idioma", "Match voice to book language")
        )
        self.auto_voice.setToolTip(
            t(
                "Al convertir, usa una voz instalada del idioma del libro.",
                "Use an installed voice in the book’s language during conversion.",
            )
        )
        self.auto_voice.setChecked(p.get("auto_voice", False))
        self.auto_voice.toggled.connect(self.voice_state)
        v.addWidget(self.auto_voice)
        v.addSpacing(4)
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
        self.profile = QComboBox()
        for name, count in [
            (t("Ahorro", "Eco"), 1),
            (t("Equilibrado", "Balanced"), 2),
            (t("Rendimiento", "Performance"), 4),
        ]:
            self.profile.addItem(name, count)
        threads = p.get("threads", 2)
        self.profile.setCurrentIndex(0 if threads == 1 else 1 if threads == 2 else 2)
        line(v, QLabel(t("Recursos", "Resources")), None, self.profile)
        v.addStretch()
        v.addWidget(QLabel(t("Carpeta de salida", "Output folder")))
        self.dest = QLineEdit(p.get("dest", str(self.store.root / "M4B")))
        browse = button("…", self.folder)
        browse.setAccessibleName(t("Elegir carpeta", "Choose folder"))
        line(v, self.dest, browse)
        self.reset = button(t("Restablecer", "Reset"), self.reset_defaults)
        line(v, button(t("Avanzado", "Advanced"), self.advanced), self.reset)
        self.voice_state()
        self.style_ui()

    def reset_defaults(self):
        if (
            QMessageBox.question(
                self,
                "InkMile",
                self.t(
                    "¿Restablecer narración, carpeta y reglas de pronunciación?",
                    "Reset narration, output folder and pronunciation rules?",
                ),
            )
            != QMessageBox.Yes
        ):
            return
        self.prefs.clear()
        self.voice.setCurrentIndex(0)
        self.auto_voice.setChecked(False)
        self.speed.setValue(1)
        self.rate.setCurrentText("64")
        self.norm.setChecked(True)
        self.profile.setCurrentIndex(1)
        self.dest.setText(str(self.store.root / "M4B"))
        self.save()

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
        self.preview.setEnabled(self.local or self.auto_voice.isChecked())

    def manage(self):
        k = self.voice.currentData()
        if (
            self.local
            and QMessageBox.question(
                self, "InkMile", self.t("¿Eliminar voz?", "Delete voice?")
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
        self.stop_preview()
        row = self.current()
        key = row["id"] if row else None

        def render():
            if key is not None:
                book = self.store.prepare(key)
                if book:
                    for chapter in book["chapters"]:
                        text = chapter["text"].strip()
                        if text:
                            opt["sample_text"] = text[:320]
                            opt["sample_lang"] = book.get("lang", "")
                            break
            return self.core.preview(self.store.root, opt)

        self.work(
            render,
            self.play,
            self.t("Preparando muestra…", "Preparing sample…"),
        )

    def stop_preview(self):
        if self.player is None:
            return
        player, self.player = self.player, None
        player.stop()
        player.setSource(QUrl())
        player.deleteLater()

    def play(self, audio):
        from PySide6.QtCore import QBuffer, QIODevice, Qt

        try:
            from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer

            self.stop_preview()
            player = self.player = QMediaPlayer(self)
            player.setAudioOutput(QAudioOutput(player))
            # The player owns its stream until the backend has detached.
            stream = QBuffer(player)
            stream.setData(audio)
            stream.open(QIODevice.ReadOnly)

            def finished(status):
                if self.player is player and status in (
                    QMediaPlayer.EndOfMedia,
                    QMediaPlayer.InvalidMedia,
                ):
                    error = player.errorString()
                    self.stop_preview()
                    if error:
                        self.message(error)

            player.mediaStatusChanged.connect(finished, Qt.QueuedConnection)
            player.setSourceDevice(stream, QUrl("preview.wav"))
            player.play()
        except Exception as e:
            self.stop_preview()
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
        ]:
            b = QSpinBox()
            b.setRange(0, 10000)
            b.setValue(opts[key])
            form.addRow(label + " (ms)", b)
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
                    d, "InkMile", t("Usa palabra=reemplazo", "Use word=replacement")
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
