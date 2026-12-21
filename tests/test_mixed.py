"""Real offline GUI: one bad file must not poison a bilingual batch."""

import os
import shutil
import socket
import subprocess
import time
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

import core
import ui
from benchmark import SAMPLES


@pytest.mark.skipif(not os.getenv("FOLIVOZ_TEST_MODELS"), reason="needs both voices")
def test_mixed(tmp_path, monkeypatch):
    def blocked(*args, **kwargs):
        raise AssertionError("unexpected network")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    shutil.copytree(
        Path(os.environ["FOLIVOZ_TEST_MODELS"]) / "voices", tmp_path / "voices"
    )
    app = QApplication.instance() or QApplication([])
    store = core.Store(tmp_path)
    w = ui.Window(store)
    w.show()
    w.dest.setText(str(tmp_path))
    w.auto_voice.setChecked(True)
    keys = list(SAMPLES)
    paths = []
    for i, k in enumerate([keys[0], None, keys[1], keys[1], keys[0]]):
        p = tmp_path / (f"doc{i}.md" if k else "bad.epub")
        p.write_text(SAMPLES[k][1] if k else "broken", encoding="utf8")
        paths.append(str(p))
    w.add_paths(paths)
    w.start.click()
    deadline = time.monotonic() + 100
    while w.worker and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.02)
    assert not w.worker
    w.close()
    rows = store.rows()
    assert [row["status"] for row in rows] == ["done", "error", "done", "done", "done"]
    good = [row for row in rows if row["status"] == "done"]
    assert len({row["output"] for row in good}) == 4
    for row, lang in zip(good, ["spa", "eng", "eng", "spa"], strict=True):
        actual = subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "a:0",
                "-show_entries",
                "stream_tags=language",
                "-of",
                "csv=p=0",
                row["output"],
            ],
            text=True,
        )
        assert actual.strip() == lang
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-xerror",
                "-i",
                row["output"],
                "-map",
                "0:a",
                "-f",
                "null",
                "-",
            ],
            check=True,
        )
