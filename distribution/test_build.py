import hashlib
import os

import pytest


def test_onedir(tmp_path, monkeypatch):
    from distribution import build

    calls = []
    monkeypatch.setattr(build, "ROOT", tmp_path)

    def fake(command, **options):
        calls.append(command)
        (tmp_path / "dist/InkMile").mkdir(parents=True)

    monkeypatch.setattr(build.subprocess, "run", fake)
    binary = tmp_path / "ffmpeg"
    binary.write_bytes(b"demo")
    build.freeze([binary])
    (command,) = calls
    assert {
        "--onedir",
        "main.py",
        "piper_tts",
        "pypdfium2",
        "pypdfium2_raw",
        "PySide6.QtMultimedia",
    } <= set(command)
    assert (tmp_path / "dist/InkMile/ffmpeg").read_bytes() == b"demo"


def test_local_path_requires_both(tmp_path, monkeypatch):
    from distribution.build import media

    monkeypatch.setenv("PATH", str(tmp_path))
    for name in ("ffmpeg", "ffprobe"):
        with pytest.raises(SystemExit):
            media(None, None, None)
        tool = tmp_path / (name + (".exe" if os.name == "nt" else ""))
        tool.touch(mode=0o755)
    assert media(None, None, None) == []


def test_supplied_tools_require_matching_digests(tmp_path):
    from distribution.build import media

    tools = []
    hashes = []
    for name in ("ffmpeg", "ffprobe"):
        tool = tmp_path / (name + (".exe" if os.name == "nt" else ""))
        tool.write_bytes(name.encode())
        tool.chmod(0o755)
        tools.append(tool)
        hashes.append(hashlib.sha256(name.encode()).hexdigest())
    assert media(tmp_path, *hashes) == tools
    for args in [
        (tmp_path, None, None),
        (None, *hashes),
        (tmp_path, *reversed(hashes)),
    ]:
        with pytest.raises(SystemExit):
            media(*args)
    tools[1].write_bytes(b"changed")
    with pytest.raises(SystemExit):
        media(tmp_path, *hashes)


def test_checksum(tmp_path):
    from distribution.build import checksum

    artifact = tmp_path / "package.exe"
    artifact.write_bytes(b"demo")
    checksum(artifact)
    assert (tmp_path / "SHA256SUMS").read_bytes() == hashlib.sha256(
        b"demo"
    ).hexdigest().encode() + b"  package.exe\n"
