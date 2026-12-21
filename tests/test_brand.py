from pathlib import Path
import main


def test_data_root(tmp_path, monkeypatch):
    for key in ("INKMILE_HOME", "FOLIVOZ_HOME"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    assert main.data_root() == tmp_path / ".inkmile"
    old = tmp_path / ".folivoz"
    old.mkdir()
    (tmp_path / ".inkmile").mkdir()
    assert main.data_root() == old
    monkeypatch.setenv("FOLIVOZ_HOME", str(tmp_path / "legacy"))
    assert main.data_root() == tmp_path / "legacy"
    monkeypatch.setenv("INKMILE_HOME", str(tmp_path))
    assert main.data_root() == tmp_path
