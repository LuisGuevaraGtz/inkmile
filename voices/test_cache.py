import hashlib
import os
from pathlib import Path
from unittest.mock import patch

import pytest

import voices

ES = "es_MX-ald-medium"
EN = "en_US-ljspeech-medium"
DEMO = Path(__file__).resolve().parents[1] / ".cache/demo"


def test_status_cache_and_cold_verification(tmp_path, monkeypatch):
    model, config = voices._paths(tmp_path, ES)
    model.parent.mkdir()
    model.write_bytes(b"model")
    config.write_bytes(b"{}")
    monkeypatch.setitem(
        voices._PINS,
        ES,
        tuple(hashlib.sha256(p.read_bytes()).hexdigest() for p in (model, config)),
    )
    with patch.object(voices, "_valid", wraps=voices._valid) as valid:
        assert voices.installed(tmp_path, ES)
        assert voices.installed(tmp_path, ES)
        assert valid.call_count == 2
    stamp = config.stat()
    config.write_bytes(b"[]")
    os.utime(config, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
    assert not voices.installed(tmp_path, ES)
    monkeypatch.setattr(voices, "installed", lambda *_: True)
    with pytest.raises(ValueError, match="SHA-256"):
        voices.load(tmp_path, ES, 1, 1)


@pytest.mark.skipif(
    not all(p.is_file() for key in (ES, EN) for p in voices._paths(DEMO, key)),
    reason="local demo voices unavailable",
)
def test_offline_reuse_and_eviction():
    import onnxruntime as ort

    with patch.object(ort, "InferenceSession", wraps=ort.InferenceSession) as sessions:
        first = voices.load(DEMO, ES, 1, 1)
        fast = voices.load(DEMO, ES, 2, 1)
        assert sessions.call_count == 1
        assert len(first("Hola mundo.")) > len(fast("Hola mundo.")) > 0
        assert voices.load(DEMO, EN, 1, 1)("Hello world.")
        voices.load(DEMO, ES, 1, 1)
        voices.load(DEMO, ES, 1, 2)
        assert sessions.call_count == 4
