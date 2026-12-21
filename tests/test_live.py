"""Opt-in integration: point INKMILE_TEST_MODELS at the directory containing voices/."""

import os
import sys
import subprocess
import time
import shutil
import socket
from pathlib import Path
import pytest
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest

pytestmark = pytest.mark.skipif(
    not os.getenv("INKMILE_TEST_MODELS"), reason="needs local Piper models"
)


def test_kill(tmp_path):
    import core
    import threading
    from benchmark import SAMPLES

    key = next(iter(SAMPLES))
    path = tmp_path / "book.md"
    path.write_text(SAMPLES[key][1], encoding="utf8")
    shutil.copytree(
        Path(os.environ["INKMILE_TEST_MODELS"]) / "voices", tmp_path / "voices"
    )
    store = core.Store(tmp_path)
    i = store.add(path)
    opts = dict(
        voice=key,
        speed=1,
        threads=2,
        kbps=64,
        dest=str(tmp_path),
        chapter=700,
        paragraph=200,
        normalize=True,
        rules={},
    )
    code = (
        """import os,core,threading,sys
s=core.Store(sys.argv[1]);update=s.update
def die(*args,**kwargs):
 update(*args,**kwargs)
 if kwargs.get('samples'):os._exit(95)
s.update=die
"""
        + f"s.run({i!r},{opts!r},threading.Event())"
    )
    assert (
        subprocess.run(
            [sys.executable, "-c", code, str(tmp_path)], timeout=60
        ).returncode
        == 95
    )
    store = core.Store(tmp_path)
    assert store.get(i)["status"] == "paused"
    part = next(tmp_path.rglob("*.pcm"))
    stamp = part.stat().st_mtime_ns
    store.run(i, opts, threading.Event())
    assert part.stat().st_mtime_ns == stamp and store.get(i)["status"] == "done"


def test_window(tmp_path, monkeypatch):
    import core
    import ui
    from benchmark import SAMPLES

    def offline(*a, **kw):
        raise AssertionError("network")

    monkeypatch.setattr(socket.socket, "connect", offline)
    app = QApplication.instance() or QApplication([])
    shutil.copytree(
        Path(os.environ["INKMILE_TEST_MODELS"]) / "voices", tmp_path / "voices"
    )
    store = core.Store(tmp_path)
    w = ui.Window(store)
    w.show()
    w.resize(1090, 680)
    w.voice.setCurrentIndex(w.voice.findData("es_MX-ald-medium"))
    w.rate.setCurrentText("64")
    w.dest.setText(str(tmp_path / "M4B"))
    for title in ("El faro", "La bahía"):
        path = tmp_path / (title + ".md")
        path.write_text(next(iter(SAMPLES.values()))[1], encoding="utf8")
        w.add_paths([str(path)])
    w.start.click()
    start = time.time()
    ticks = 0
    while w.worker and time.time() - start < 70:
        app.processEvents()
        time.sleep(0.02)
        ticks += 1
    assert ticks > 10
    assert [r["status"] for r in store.rows()] == ["done", "done"], [
        (r["detail"], r["status"]) for r in store.rows()
    ]
    if os.getenv("INKMILE_SCREENSHOTS"):
        for dark, name in [(False, "claro"), (True, "oscuro")]:
            if w.dark != dark:
                w.switch()
            w.dest.setText("Audiolibros")
            w.table.clearSelection()
            w.detail.clear()
            QTest.qWait(60)
            w.detail.clear()
            assert w.grab().save(f"docs/{name}.png")
    w.close()
