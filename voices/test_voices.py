import hashlib
import io
import urllib.request

import pytest

import voices


def test_catalog():
    for lang in ("es_MX", "en_US"):
        keys = [k for k in voices.CATALOG if k.startswith(lang)]
        assert len(keys) == 2
        for k in keys:
            assert voices.CATALOG[k]["lang"] == lang[:2]
            assert voices.CATALOG[k]["mb"] >= 63
            for digest in voices._PINS[k]:
                assert len(
                    bytes.fromhex(digest)
                ) == 32 and digest in voices.fingerprint(k)


KEY = "es_MX-ald-medium"


@pytest.fixture
def local(monkeypatch):
    data = [b"model", b"{}"]
    monkeypatch.setitem(
        voices._PINS, KEY, tuple(hashlib.sha256(b).hexdigest() for b in data)
    )

    def response(url, timeout):
        assert voices._REV in url
        return io.BytesIO(data[int(url.endswith(".json"))])

    monkeypatch.setattr(urllib.request, "urlopen", response)
    return data


def test_lifecycle(tmp_path, local):
    assert not voices.installed(tmp_path, KEY)
    voices.download(tmp_path, KEY)
    assert voices.installed(tmp_path, KEY)
    voices.remove(tmp_path, KEY)
    assert not voices.installed(tmp_path, KEY)


@pytest.mark.parametrize("index", [0, 1])
def test_bad_download(tmp_path, local, index):
    local[index] += b"!"
    with pytest.raises(ValueError, match="SHA"):
        voices.download(tmp_path, KEY)
    assert not list(tmp_path.rglob("*.onnx*"))


def test_load_checks_config(tmp_path, local):
    voices.download(tmp_path, KEY)
    next(tmp_path.rglob("*.json")).write_bytes(b"[]")
    assert not voices.installed(tmp_path, KEY)
    with pytest.raises(ValueError, match="SHA"):
        voices.load(tmp_path, KEY, 1, 2)


def test_load(tmp_path, local, monkeypatch):
    from types import SimpleNamespace

    import onnxruntime as ort
    import piper_tts as p

    voices.download(tmp_path, KEY)

    def session(model, sess_options, providers):
        assert sess_options.intra_op_num_threads == 3
        assert providers == ["CPUExecutionProvider"]
        return object()

    def synthesize(self, text, syn_config):
        assert syn_config.length_scale == 0.5
        for chunk in (b"12", b"34"):
            yield SimpleNamespace(audio_int16_bytes=chunk)

    monkeypatch.setattr(ort, "InferenceSession", session)
    monkeypatch.setattr(
        p.PiperConfig,
        "from_dict",
        lambda data: SimpleNamespace(sample_rate=22050, length_scale=1.0),
    )
    monkeypatch.setattr(p.PiperVoice, "synthesize", synthesize)
    voice = voices.load(tmp_path, KEY, 2, 3)
    assert voice.rate == 22050 and voice("Hola") == b"1234"
