"""Provision verified build tools and exercise an installed package on a fresh runner."""

import os
import subprocess
import tarfile
import zipfile
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from build import VERSION, digest

ROOT = Path(__file__).resolve().parents[1]
WIN = os.name == "nt"


def run(*args, **kw):
    subprocess.run(args, check=True, timeout=600, **kw)


def fetch(dest, owner, version, name, expected):
    path = dest / name
    run("gh", "release", "download", version, "-R", owner, "-p", name, "-D", dest)
    if digest(path) != expected:
        raise ValueError(f"Upstream changed: {name}. Review before updating the pin.")
    return path


def provision(dest):
    if WIN:
        archive = fetch(
            dest,
            "astral-sh/uv",
            "0.14.0",
            "uv-x86_64-pc-windows-msvc.zip",
            "4599e5fcab7f4eb1c1524c2ead0a95f825971b5d32015cdc22477193b4b7e27f",
        )
        with zipfile.ZipFile(archive) as z:
            z.extract("uv.exe", dest)
        os.environ["INKMILE_UV"] = str(dest / "uv.exe")
    else:
        archive = fetch(
            dest,
            "astral-sh/uv",
            "0.14.0",
            "uv-x86_64-unknown-linux-gnu.tar.gz",
            "5ef099434875a9c9178db4c6d058b829f9b0619aaf9258ee38dec848acc216b9",
        )
        with tarfile.open(archive) as z:
            (dest / "uv").write_bytes(
                z.extractfile("uv-x86_64-unknown-linux-gnu/uv").read()
            )
        (dest / "uv").chmod(0o755)
        os.environ["INKMILE_UV"] = str(dest / "uv")
        tool = fetch(
            dest,
            "AppImage/appimagetool",
            "continuous",
            "appimagetool-x86_64.AppImage",
            "e8c1169c4af66c3184d7ee110713d4be04befe671fa358e2c1591ee840553b03",
        )
        tool.rename(dest / "appimagetool").chmod(0o755)
        os.environ["APPIMAGE_RUNTIME"] = str(
            fetch(
                dest,
                "AppImage/type2-runtime",
                "continuous",
                "runtime-x86_64",
                "617aa77314d57c8b8e4fae9c3f0b35af7b30d5529cb69e98f64f92510ed98a46",
            )
        )
        os.environ["APPIMAGE_EXTRACT_AND_RUN"] = "1"
        os.environ["PATH"] = str(dest) + os.pathsep + os.environ["PATH"]


def verify(book):
    run(
        "ffmpeg", "-v", "error", "-xerror", "-i", book, "-map", "0:a", "-f", "null", "-"
    )
    data = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_chapters",
                "-show_streams",
                "-of",
                "json",
                book,
            ]
        )
    )
    chapters = data["chapters"]
    if [c["tags"]["title"] for c in chapters] != ["Uno", "Dos"] or not any(
        s["codec_name"] == "aac" for s in data["streams"]
    ):
        raise ValueError("Missing chapters or AAC")
    print("Verified AAC, Uno / Dos:", book.stat().st_size, "bytes")


def smoke(asset, temp):
    models = Path(os.environ["INKMILE_TEST_MODELS"]).resolve()
    install = temp / "InkMile test"
    if WIN:
        run(asset, "/S", f"/D={install}", cwd=temp)
        command = ["cmd.exe", "/d", "/c", "InkMile.cmd", "--smoke"]
    else:
        command = [asset, "--appimage-extract-and-run", "--smoke"]
    for attempt in range(2):
        env = os.environ.copy()
        if attempt:
            env["UV_OFFLINE"] = "1"
        run(*command, cwd=install if WIN else temp, env=env)
        verify(models / "smoke.m4b")
        (models / "smoke.m4b").rename(models / f"pass{attempt}.m4b")
    if WIN:
        run(install / "Uninstall.exe", "/S", f"_?={install}", cwd=temp)
        if (install / "InkMile.cmd").exists():
            raise RuntimeError("Uninstall failed")


if __name__ == "__main__":
    import sys

    with TemporaryDirectory() as d:
        temp = Path(d)
        provision(temp)
        os.environ.pop("GH_TOKEN", None)
        run(sys.executable, "distribution/online.py")
        suffix = "Setup.exe" if WIN else "x86_64.AppImage"
        asset = ROOT / "dist/online" / f"InkMile-{VERSION}-{suffix}"
        before = digest(asset)
        smoke(asset, temp)
        if digest(asset) != before:
            raise RuntimeError("Package changed during test")
