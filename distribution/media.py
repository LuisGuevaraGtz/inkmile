"""Expose the locked platform wheel to CI and the online edition."""

import os
import sysconfig
from pathlib import Path


def binaries():
    folder = Path(sysconfig.get_path("purelib")) / "ffmpeg/binaries"
    for name in ("ffmpeg", "ffprobe"):
        file = folder / (name + (".exe" if os.name == "nt" else ""))
        if not file.is_file():
            raise FileNotFoundError(file)
        if os.name != "nt" and not os.access(file, os.X_OK):
            file.chmod(0o755)
    return folder


if __name__ == "__main__":
    with open(os.environ["GITHUB_PATH"], "a", encoding="utf8") as stream:
        print(binaries(), file=stream)
