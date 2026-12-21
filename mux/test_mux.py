import json
import math
import struct
import subprocess

import pytest

import mux


@pytest.fixture
def book(tmp_path):
    paths = []
    for i, n in enumerate((70001, 22050)):
        p = tmp_path / f"voz {i}.pcm"
        p.write_bytes(
            b"".join(struct.pack("<h", int(400 * math.sin(j / 8))) for j in range(n))
        )
        paths.append(p)
    return {
        "parts": paths,
        "rate": 22050,
        "markers": [("Uno;#=\\\n[CHAPTER]", 0, 70001), ("Dos ñ", 70001, 92051)],
        "title": "Título #1",
        "author": "A = B",
        "lang": "es",
        "cover": None,
        "kbps": 64,
        "normalize": False,
        "output": tmp_path / "á book.m4b",
    }


def probe(path):
    return json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_format",
                "-show_streams",
                "-show_chapters",
                "-of",
                "json",
                path,
            ]
        )
    )


def test_normalized_cover(book, tmp_path):
    from PySide6.QtGui import QImage

    pic = QImage(40, 60, QImage.Format.Format_RGB32)
    pic.fill(0xFF33FF00)
    path = tmp_path / "art.png"
    assert pic.save(str(path))
    book.update(normalize=True, cover=path.read_bytes())
    mux.encode(**book)
    data = probe(book["output"])
    (art,) = [s for s in data["streams"] if s["disposition"]["attached_pic"]]
    assert (art["width"], art["height"]) == (40, 60)
    samples = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            book["output"],
            "-map",
            "0:a",
            "-f",
            "s16le",
            "-",
        ]
    )
    assert max(x for (x,) in struct.iter_unpack("<h", samples)) > 1000


@pytest.mark.parametrize(
    "bad", ["odd", "overlap", "past_end", "empty", "rate", "suffix", "bitrate"]
)
def test_invalid(book, bad):
    if bad == "odd":
        book["parts"][0].write_bytes(b"x")
    if bad == "overlap":
        book["markers"][1] = ("oops", 50000, 92051)
    if bad == "past_end":
        book["markers"][1] = ("oops", 70001, 92052)
    if bad == "empty":
        book["parts"] = []
    if bad == "rate":
        book["rate"] = 0
    if bad == "suffix":
        book["output"] = book["output"].with_suffix(".mp3")
    if bad == "bitrate":
        book["kbps"] = -1
    with pytest.raises(ValueError):
        mux.encode(**book)
    assert not book["output"].exists()


def test_failed_verification_never_publishes(book, monkeypatch, tmp_path):
    real = subprocess.run

    def corrupt(args, **kw):
        result = real(args, **kw)
        if args[0] == "ffprobe":
            report = json.loads(result.stdout)
            report["chapters"][0]["end_time"] = "1.1"
            result.stdout = json.dumps(report).encode()
        return result

    monkeypatch.setattr(subprocess, "run", corrupt)
    with pytest.raises(RuntimeError, match="ffprobe"):
        mux.encode(**book)
    assert set(tmp_path.iterdir()) == set(book["parts"])


@pytest.mark.parametrize(
    "bad",
    [
        b"#EXTM3U\nfile:///nonexistent",
        b"\xff\xd8\xffbroken",
        b"\x89PNG\r\n\x1a\nbroken",
    ],
)
def test_bad_art_short_audio(book, bad):
    book["parts"][0].write_bytes(bytes(4410))
    book.update(parts=book["parts"][:1], markers=[], normalize=True, cover=bad, lang="")
    mux.encode(**book)
    assert [s["codec_type"] for s in probe(book["output"])["streams"]] == ["audio"]


def test_existing_output(book):
    book["output"].write_bytes(b"original")
    with pytest.raises(FileExistsError):
        mux.encode(**book)
    assert book["output"].read_bytes() == b"original"


def test_short_normalized_speech_is_not_muted(book):
    book["parts"][0].write_bytes(book["parts"][0].read_bytes()[:4410])
    book.update(parts=book["parts"][:1], markers=[("Short", 0, 2205)], normalize=True)
    mux.encode(**book)
    pcm = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            book["output"],
            "-map",
            "0:a",
            "-f",
            "s16le",
            "-",
        ]
    )
    assert any(pcm)


def test_many_chapters_long_metadata(book):
    title = "El #1;=\\\n[CHAPTER] 🎧" * 10000
    author = "A;#=\\\n[CHAPTER]\nartist=otro"
    markers = [(f"Capítulo {i}", i * 300, (i + 1) * 300) for i in range(306)]
    markers.append((title, 91800, 92051))
    book.update(title=title, author=author, markers=markers)
    mux.encode(*book.values())
    data = probe(book["output"])
    tags = data["format"]["tags"]
    assert tags["artist"] == author
    assert tags["album"] == tags["title"]
    assert [c["tags"]["title"] for c in data["chapters"][:-1]] == [
        m[0] for m in markers[:-1]
    ]
    for text in (tags["title"], data["chapters"][-1]["tags"]["title"]):
        assert len(text) > 100 and title.startswith(text) and "�" not in text


@pytest.mark.parametrize(
    "rate,kbps,normalize,seconds",
    [
        (16000, 32, False, 1),
        (22050, 64, True, 3),
        (24000, 96, True, 15),
        (44100, 128, False, 4),
    ],
)
def test_mono_duration(book, rate, kbps, normalize, seconds):
    n = rate * seconds + 37
    p = book["parts"][0]
    p.write_bytes((p.read_bytes() * (1 + n // 70001))[: 2 * n])
    book.update(
        parts=[p], rate=rate, markers=[("One", 0, n)], kbps=kbps, normalize=normalize
    )
    mux.encode(**book)
    data = probe(book["output"])
    (audio,) = [s for s in data["streams"] if s["codec_type"] == "audio"]
    assert (audio["channels"], int(audio["sample_rate"])) == (1, rate)
    for item in (audio, data["format"]):
        assert abs(float(item["duration"]) - n / rate) < 0.002
    pcm = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-xerror",
            "-i",
            book["output"],
            "-map",
            "0:a",
            "-f",
            "s16le",
            "-",
        ]
    )
    assert n - 64 <= len(pcm) // 2 < n + 1025
    assert any(pcm[-4096:])


def test_pcm_shrinks_during_encode(book, monkeypatch):
    def shrink(data, path):
        part = book["parts"][-1]
        part.write_bytes(part.read_bytes()[:-2])
        return False

    monkeypatch.setattr(mux, "_cover", shrink)
    with pytest.raises(RuntimeError, match="PCM"):
        mux.encode(**book)
    assert not book["output"].exists()


@pytest.mark.parametrize(
    "bad", ["format", "duration", "title", "rate", "short", "language"]
)
def test_reject_bad_container(book, monkeypatch, bad):
    real = subprocess.run

    def corrupt(args, **kw):
        result = real(args, **kw)
        if args[0] == "ffprobe":
            data = json.loads(result.stdout)
            fmt = data.setdefault("format", {})
            audio = next(s for s in data["streams"] if s["codec_type"] == "audio")
            if bad == "format":
                fmt["format_name"] = "matroska"
            if bad == "duration":
                fmt["duration"] = "1.0"
            if bad == "title":
                fmt.setdefault("tags", {})["title"] = "wrong"
            if bad == "rate":
                audio["sample_rate"] = "44100"
            if bad == "short":
                audio["duration"] = float(audio["duration"]) - 0.04
            if bad == "language":
                audio["tags"]["language"] = "eng"
            result.stdout = json.dumps(data).encode()
        return result

    monkeypatch.setattr(subprocess, "run", corrupt)
    with pytest.raises(RuntimeError, match="ffprobe"):
        mux.encode(**book)
    assert not book["output"].exists()


def test_truncated_mp4_never_published(book, monkeypatch):
    book["markers"] = []
    stream = mux._stream

    def truncate(command, parts, log):
        stream(command, parts, log)
        with open(command[-1], "r+b") as file:
            file.truncate(file.seek(0, 2) - 1)

    monkeypatch.setattr(mux, "_stream", truncate)
    with pytest.raises(RuntimeError):
        mux.encode(**book)
    assert not book["output"].exists()


def test_book(book):
    mux.encode(**book)
    data = probe(book["output"])
    (audio,) = [s for s in data["streams"] if s["codec_type"] == "audio"]
    assert (
        audio["codec_name"],
        audio["channels"],
        audio["sample_rate"],
        audio["tags"]["language"],
    ) == ("aac", 1, "22050", "spa")
    tags = data["format"]["tags"]
    assert (tags["title"], tags["artist"]) == (book["title"], book["author"])
    for c, (name, a, b) in zip(data["chapters"], book["markers"], strict=True):
        assert c["tags"]["title"] == name
        assert abs(float(c["start_time"]) - a / 22050) < 0.001
        assert abs(float(c["end_time"]) - b / 22050) < 0.001
