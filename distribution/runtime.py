"""PyInstaller: prefer verified bundled tools over the host PATH."""

import os
import sys
from pathlib import Path

if getattr(sys, "frozen", False):
    # The Linux loader has already captured the bundle search path for
    # this process. Host FFmpeg/Tesseract must not load Qt's private libav*.
    if sys.platform.startswith("linux"):
        original = os.environ.get("LD_LIBRARY_PATH_ORIG")
        if original:
            os.environ["LD_LIBRARY_PATH"] = original
        else:
            os.environ.pop("LD_LIBRARY_PATH", None)
    folder = Path(sys.executable).parent
    suffix = ".exe" if os.name == "nt" else ""
    if all((folder / (name + suffix)).is_file() for name in ("ffmpeg", "ffprobe")):
        os.environ["PATH"] = str(folder) + os.pathsep + os.environ.get("PATH", "")
