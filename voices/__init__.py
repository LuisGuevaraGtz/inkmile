"""Opt-in Piper voices. See LICENSES.md before downloading."""

import hashlib
import json
import math
import urllib.request
from pathlib import Path
from tempfile import TemporaryDirectory

_REV = "496a42ec36e99a5b544de784a102fbbb35b9967d"
# SHA-256 of ONNX (LFS oid), then of the corresponding JSON bytes.
_PINS = {
    "es_MX-ald-medium": (
        "6ca4b9bc22b3fa19792c212822186fa0f34cb73c1bdced6be83e4038aa946e10",
        "94bd0137c7736b2b13ec5c04943e4a0a121b2793ad4bf20c64d625365839edc9",
    ),
    "es_MX-claude-high": (
        "3ef40a71ea63852cd8ab7e6fa7d2ecdcfa67a0b47c9c48e3f10e02ee02083ea0",
        "1afc81f703c0e4cb3b4d7c0dca096b8b54a98806807f0170cf5eb5557723c12d",
    ),
    "en_US-ljspeech-medium": (
        "6f52a751e2349abe7a76735eb09dc1875298c77ea2342ffd2fef79ff81b87f22",
        "141d612cc0a95ed7efc1ca936b845c2364967f2e9217c5dbfcf69fc4d6c65860",
    ),
    "en_US-joe-medium": (
        "abf4b998e34045cbd00eaf050de2de620f81ded6eb8b85a24b022a1c2b3f08d2",
        "9b91a652090ffa8a49e36569afa9acc8ead2b3a22a950e8e6ca11914f3e85d56",
    ),
}
CATALOG = {k: {"label": k.replace("-", " · "), "lang": k[:2], "mb": 64} for k in _PINS}


def fingerprint(key: str) -> str:
    return ":".join(_PINS[key])


def _paths(root: Path, key: str):
    if key not in _PINS:
        raise KeyError(key)
    return tuple(root / "voices" / (key + suffix) for suffix in (".onnx", ".onnx.json"))


def _valid(path: Path, digest: str) -> bool:
    if not path.is_file():
        return False
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest() == digest


def installed(root: Path, key: str) -> bool:
    return key in _PINS and all(
        _valid(p, d) for p, d in zip(_paths(root, key), _PINS[key], strict=True)
    )


def remove(root: Path, key: str) -> None:
    for p in _paths(root, key):
        p.unlink(missing_ok=True)


def download(root: Path, key: str) -> None:
    paths = _paths(root, key)
    if installed(root, key):
        return
    locale, name, quality = key.split("-")
    base = f"https://huggingface.co/rhasspy/piper-voices/resolve/{_REV}/{locale[:2]}/{locale}/{name}/{quality}/"
    directory = paths[0].parent
    directory.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=directory) as temp:
        for target, digest in zip(paths, _PINS[key], strict=True):
            staged = Path(temp) / target.name
            limit = 65536 if target.suffix == ".json" else 64000000
            with (
                urllib.request.urlopen(base + target.name, timeout=60) as response,
                staged.open("wb") as f,
            ):
                while block := response.read(256 * 1024):
                    if f.tell() + len(block) > limit:
                        raise ValueError(f"Oversize: {target.name}")
                    f.write(block)
            if not _valid(staged, digest):
                raise ValueError(f"SHA-256 mismatch: {target.name}")
        for target in reversed(paths):
            (Path(temp) / target.name).replace(target)


def load(root: Path, key: str, speed: float, threads: int):
    if not math.isfinite(speed) or speed <= 0 or threads < 1:
        raise ValueError("Invalid speed or threads")
    model, config = _paths(root, key)
    if not installed(root, key):
        raise ValueError(f"{key}: missing files or SHA-256 mismatch")
    import onnxruntime as ort
    from piper_tts import PiperConfig, PiperVoice, SynthesisConfig

    options = ort.SessionOptions()
    options.intra_op_num_threads = threads
    options.inter_op_num_threads = 1
    session = ort.InferenceSession(
        str(model), sess_options=options, providers=["CPUExecutionProvider"]
    )
    params = PiperConfig.from_dict(json.loads(config.read_bytes()))
    voice = PiperVoice(session=session, config=params, download_dir=model.parent)
    settings = SynthesisConfig(length_scale=params.length_scale / speed)

    def speak(text: str) -> bytes:
        return b"".join(
            chunk.audio_int16_bytes
            for chunk in voice.synthesize(text, syn_config=settings)
        )

    speak.rate = params.sample_rate
    return speak
