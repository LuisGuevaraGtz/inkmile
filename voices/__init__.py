"""Opt-in Piper voices. See LICENSES.md before downloading."""

import hashlib
import json
import math
import stat
import urllib.request
from functools import lru_cache
from http.client import HTTPException
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock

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


_lock = Lock()


def _limit(path):
    return 65536 if path.suffix == ".json" else 64000000


def _signature(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= _limit(path):
        raise ValueError(
            f"Invalid file or size: {path.name}. Download the voice again."
        )
    # Windows ctime records creation. Detect even same-length config rewrites.
    config = path.read_bytes() if path.suffix == ".json" else None
    return (
        info.st_dev,
        info.st_ino,
        info.st_size,
        info.st_mtime_ns,
        info.st_ctime_ns,
        config,
    )


@lru_cache(maxsize=32)
def _status(path, digest, signature):
    return _valid(path, digest) and signature == _signature(path)


def installed(root: Path, key: str) -> bool:
    if key not in _PINS:
        return False
    try:
        return all(
            _status(p, d, _signature(p))
            for p, d in zip(_paths(root.absolute(), key), _PINS[key], strict=True)
        )
    except (OSError, ValueError):
        return False


def _invalidate():
    _status.cache_clear()
    _model.cache_clear()


def remove(root: Path, key: str) -> None:
    paths = _paths(root, key)
    with _lock:
        _invalidate()
        for p in paths:
            p.unlink(missing_ok=True)


def download(root: Path, key: str) -> None:
    paths = _paths(root, key)
    if installed(root, key):
        return
    locale, name, quality = key.split("-")
    base = f"https://huggingface.co/rhasspy/piper-voices/resolve/{_REV}/{locale[:2]}/{locale}/{name}/{quality}/"
    directory = paths[0].parent
    try:
        directory.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=directory) as temp:
            stage = Path(temp)
            for target, digest in zip(paths, _PINS[key], strict=True):
                _fetch(base + target.name, stage / target.name, digest)
            with _lock:
                _invalidate()
                _publish(stage, *paths)
    except (OSError, HTTPException) as exc:
        raise OSError(
            f"Cannot install {key}: {exc}. Check connection, disk space and permissions."
        ) from exc


class SecureRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.startswith("https://"):
            raise ValueError("Unsafe download redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _open(url, timeout):
    if not url.startswith("https://"):
        raise ValueError("HTTPS required")
    return urllib.request.build_opener(SecureRedirect()).open(url, timeout=timeout)


def _fetch(url, staged, digest):
    limit = _limit(staged)
    with _open(url, timeout=60) as response:
        if not getattr(response, "url", url).startswith("https://"):
            raise ValueError(f"Unsafe download redirect: {staged.name}")
        length = getattr(response, "headers", {}).get("Content-Length")
        if length is not None:
            if not length.isascii() or not length.isdecimal() or len(length) > 20:
                raise ValueError(f"Invalid Content-Length: {staged.name}")
            if int(length) > limit:
                raise ValueError(f"Oversize: {staged.name}")
        with staged.open("xb") as f:
            while block := response.read(256 * 1024):
                if f.tell() + len(block) > limit:
                    raise ValueError(f"Oversize: {staged.name}")
                f.write(block)
            if length is not None and f.tell() != int(length):
                raise ValueError(
                    f"Content-Length mismatch: {staged.name}. Retry download."
                )
    if not _valid(staged, digest):
        raise ValueError(f"SHA-256 mismatch: {staged.name}. Download rejected.")


def _publish(stage, model, config):
    # Publish the model last; restore the previous config if either rename fails.
    backup = stage / "previous"
    had_config = config.is_file() or config.is_symlink()
    if had_config:
        config.replace(backup)
    try:
        (stage / config.name).replace(config)
        (stage / model.name).replace(model)
    except OSError:
        if had_config:
            backup.replace(config)
        elif config.is_file():
            config.unlink()
        raise


def _verified(path, digest):
    # ORT receives the exact bytes verified, not a path it could reopen.
    with path.open("rb") as f:
        data = f.read(_limit(path) + 1)
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"SHA-256 mismatch: {path.name}. Download the voice again.")
    return data


@lru_cache(maxsize=1)
def _model(paths, pins, signatures, threads):
    import onnxruntime as ort
    from piper_tts import PiperConfig, PiperVoice

    model, config = paths
    params = PiperConfig.from_dict(json.loads(_verified(config, pins[1])))
    options = ort.SessionOptions()
    options.intra_op_num_threads = threads
    options.inter_op_num_threads = 1
    session = ort.InferenceSession(
        _verified(model, pins[0]),
        sess_options=options,
        providers=["CPUExecutionProvider"],
    )
    if signatures != tuple(map(_signature, paths)):
        raise ValueError(
            f"{model.name} or its configuration changed while loading. Retry."
        )
    return PiperVoice(session=session, config=params, download_dir=model.parent), params


def load(root: Path, key: str, speed: float, threads: int):
    if not math.isfinite(speed) or speed <= 0 or threads < 1:
        raise ValueError("Invalid speed or threads")
    paths = _paths(root.absolute(), key)
    with _lock:
        try:
            voice, params = _model(
                paths, _PINS[key], tuple(map(_signature, paths)), threads
            )
        except OSError as exc:
            _model.cache_clear()
            raise ValueError(
                f"{key}: missing or unreadable files. Download the voice again. ({exc})"
            ) from exc
        except ValueError:
            _model.cache_clear()
            raise
    from piper_tts import SynthesisConfig

    settings = SynthesisConfig(length_scale=params.length_scale / speed)

    def speak(text: str) -> bytes:
        return b"".join(
            chunk.audio_int16_bytes
            for chunk in voice.synthesize(text, syn_config=settings)
        )

    speak.rate = params.sample_rate
    return speak
