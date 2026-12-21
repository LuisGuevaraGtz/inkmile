import hashlib
import io
from pathlib import Path

import pytest

import voices

KEY = "es_MX-ald-medium"


@pytest.fixture
def responses(monkeypatch):
    data = (b"model", b"{}")
    monkeypatch.setitem(
        voices._PINS, KEY, tuple(hashlib.sha256(b).hexdigest() for b in data)
    )
    streams = [io.BytesIO(b) for b in data]
    monkeypatch.setattr(
        voices,
        "_open",
        lambda url, timeout: streams[int(url.endswith(".json"))],
    )
    return streams


@pytest.mark.parametrize("size", ["999999999", "1", "-2", "bad"])
def test_bad_length(tmp_path, responses, size):
    responses[1].headers = {"Content-Length": size}
    with pytest.raises(ValueError, match="Content-Length|Oversize"):
        voices.download(tmp_path, KEY)
    assert not list((tmp_path / "voices").iterdir())


def test_rollback(tmp_path, responses, monkeypatch):
    model, config = voices._paths(tmp_path, KEY)
    model.parent.mkdir()
    config.write_bytes(b"previous")
    replace = Path.replace

    def fail(path, target):
        if target == model:
            raise OSError("disk full")
        return replace(path, target)

    monkeypatch.setattr(Path, "replace", fail)
    with pytest.raises(OSError, match="disk full"):
        voices.download(tmp_path, KEY)
    assert config.read_bytes() == b"previous"
    assert list(model.parent.iterdir()) == [config]


def test_network_error(tmp_path, monkeypatch):
    def offline(url, timeout):
        raise TimeoutError("offline")

    monkeypatch.setattr(voices, "_open", offline)
    with pytest.raises(OSError, match=KEY):
        voices.download(tmp_path, KEY)
