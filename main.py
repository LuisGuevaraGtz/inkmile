import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


def main():
    from PySide6.QtCore import QLockFile, QTimer
    from PySide6.QtWidgets import QApplication, QMessageBox
    from core import Store
    from ui import Window

    app = QApplication(sys.argv)
    app.setApplicationName("FoliVoz")
    app.setDesktopFileName("folivoz")
    test = "--smoke" in sys.argv
    scratch = TemporaryDirectory() if test else None
    root = Path(
        scratch.name if scratch else os.getenv("FOLIVOZ_HOME", Path.home() / ".folivoz")
    ).resolve()
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    lock = QLockFile(str(root / "app.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(100):
        QMessageBox.warning(
            None, "FoliVoz", "Cola en uso o sin acceso / Queue busy or inaccessible"
        )
        return 1
    try:
        window = Window(Store(root))
        window.show()
        if test:
            if os.getenv("FOLIVOZ_TEST_MODELS"):
                import shutil
                import threading

                models = Path(os.environ["FOLIVOZ_TEST_MODELS"]).resolve()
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
