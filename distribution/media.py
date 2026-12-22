"""Expose the locked platform wheel to CI and the online edition."""

import os
import sysconfig
from pathlib import Path


def binaries(windows=os.name == "nt"):
    folder = Path(sysconfig.get_path("purelib")) / "ffmpeg/binaries"
    if windows:
        folder /= "bin"
    for name in ("ffmpeg", "ffprobe"):
        file = folder / (name + (".exe" if windows else ""))
        if not file.is_file():
            raise FileNotFoundError(file)
        if not windows and not os.access(file, os.X_OK):
            file.chmod(0o755)
    return folder


if __name__ == "__main__":
    with open(os.environ["GITHUB_PATH"], "a", encoding="utf8") as stream:
        print(binaries(), file=stream)
