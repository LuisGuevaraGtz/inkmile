from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_native_hosts():
    for name in ("tests", "build"):
        job = (ROOT / f".github/workflows/{name}.yml").read_text()
        assert "self-hosted" not in job
        assert "ubuntu-24.04" in job and "windows-2025" in job
        assert "upload-artifact" not in job


def test_online_payload(tmp_path):
    from distribution.online import stage

    stage(tmp_path)
    assert (tmp_path / "main.py").exists()
    assert (tmp_path / "online.lock").exists()
    assert (tmp_path / "notices/LGPL2.txt").is_file()
    assert (tmp_path / "RELINK.md").is_file()
    assert not list(tmp_path.rglob("test_*.py"))
    assert not list(tmp_path.rglob("*.onnx*"))
