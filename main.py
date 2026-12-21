import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


def data_root():
    override = os.getenv("INKMILE_HOME") or os.getenv("FOLIVOZ_HOME")
    if override:
        return Path(override)
    legacy = Path.home() / ".folivoz"
    return legacy if legacy.is_dir() else Path.home() / ".inkmile"


def main():
    from PySide6.QtCore import QLockFile, QTimer
    from PySide6.QtWidgets import QApplication, QMessageBox
    from core import Store
    from ui import Window

    app = QApplication(sys.argv)
    app.setApplicationName("InkMile")
    app.setDesktopFileName("inkmile")
    test = "--smoke" in sys.argv
    scratch = TemporaryDirectory() if test else None
    root = Path(scratch.name if scratch else data_root()).resolve()
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    lock = QLockFile(str(root / "app.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(100):
        QMessageBox.warning(
            None, "InkMile", "Cola en uso o sin acceso / Queue busy or inaccessible"
        )
        return 1
    try:
        window = Window(Store(root))
        window.show()
        if test:
            if os.getenv("INKMILE_TEST_MODELS"):
                import shutil
                import threading

                models = Path(os.environ["INKMILE_TEST_MODELS"]).resolve()
                shutil.copytree(models / "voices", root / "voices")
                source = root / "smoke.md"
                source.write_text(
                    "# Uno\n\nEl faro se iluminó.\n\n# Dos\n\nSalió el sol.",
                    encoding="utf8",
                )
                job = window.store.add(source)
                options = window.options()
                options.update(voice="es_MX-ald-medium", dest=str(models))
                window.store.run(job, options, threading.Event())
            QTimer.singleShot(600, window.close)
        return app.exec()
    finally:
        lock.unlock()
        if scratch:
            scratch.cleanup()


if __name__ == "__main__":
    sys.exit(main())
