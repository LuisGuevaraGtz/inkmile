from distribution import media


def test_windows_media(tmp_path, monkeypatch):
    folder = tmp_path / "ffmpeg/binaries/bin"
    folder.mkdir(parents=True)
    for name in ("ffmpeg.exe", "ffprobe.exe"):
        (folder / name).touch()
    monkeypatch.setattr(media.sysconfig, "get_path", lambda key: str(tmp_path))
    assert media.binaries(windows=True) == folder
