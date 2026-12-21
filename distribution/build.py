import argparse
import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = "0.2.0-alpha.1"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def media(folder, ffmpeg, ffprobe):
    tools = []
    for name, expected in (("ffmpeg", ffmpeg), ("ffprobe", ffprobe)):
        filename = name + (".exe" if os.name == "nt" else "")
        if folder is None:
            if expected is not None or not shutil.which(filename):
                raise SystemExit(
                    f"Se requiere {filename} en PATH o ambos binarios con SHA-256"
                )
            continue
        path = folder / filename
        if (
            not expected
            or not path.is_file()
            or not os.access(path, os.X_OK)
            or digest(path) != expected.lower()
        ):
            raise SystemExit(f"Binario ausente o no verificado: {path}")
        tools.append(path)
    return tools


def checksum(artifact):
    artifact.with_name("SHA256SUMS").write_text(
        f"{digest(artifact)}  {artifact.name}\n", encoding="utf-8", newline="\n"
    )


def freeze(tools):
    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--onedir",
        "--windowed",
        "--noconfirm",
        "--noupx",
        "--name",
        "InkMile",
        "--specpath",
        "build",
        "--runtime-hook",
        str(ROOT / "distribution/runtime.py"),
        "--hidden-import",
        "PySide6.QtMultimedia",
        "--hidden-import",
        "PySide6.QtMultimediaWidgets",
        "--copy-metadata",
        "piper-tts",
    ]
    for package in ("piper_tts", "onnxruntime", "pypdfium2", "pypdfium2_raw"):
        command.extend(["--collect-all", package])
    subprocess.run([*command, "main.py"], cwd=ROOT, check=True)
    folder = ROOT / "dist/InkMile"
    for tool in tools:
        shutil.copy2(tool, folder / tool.name)
    return folder


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "target",
        choices=["onedir", "installer", "appimage"],
        default="onedir",
        nargs="?",
    )
    parser.add_argument("--media-dir", type=Path)
    parser.add_argument("--ffmpeg-sha256")
    parser.add_argument("--ffprobe-sha256")
    args = parser.parse_args()
    tools = media(args.media_dir, args.ffmpeg_sha256, args.ffprobe_sha256)
    if args.target == "installer" and sys.platform != "win32":
        parser.error("Se requiere Windows")
    if args.target == "appimage" and sys.platform != "linux":
        parser.error("Se requiere Linux")
    folder = freeze(tools)
    if args.target == "onedir":
        return
    output = folder.parent / args.target
    output.mkdir(exist_ok=True)
    if args.target == "installer":
        artifact = output / f"InkMile-{VERSION}-Setup.exe"
        subprocess.run(
            ["ISCC.exe", f"/DVersion={VERSION}", "distribution/windows.iss"],
            check=True,
            cwd=ROOT,
        )
    else:
        artifact = output / f"InkMile-{VERSION}-x86_64.AppImage"
        subprocess.run(
            ["bash", "distribution/appimage.sh", folder, artifact], check=True, cwd=ROOT
        )
    checksum(artifact)


if __name__ == "__main__":
    main()
