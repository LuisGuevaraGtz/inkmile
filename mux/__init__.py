"""Stream signed little-endian mono PCM into an M4B audiobook."""

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path


def _cover(data, path):
    # Never let FFmpeg autodetect untrusted files (including playlists).
    if (
        not data
        or len(data) > 16 * 1024 * 1024
        or not data.startswith((b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n"))
    ):
        return False
    from PySide6.QtCore import QBuffer, QIODevice, Qt
    from PySide6.QtGui import QImage, QImageReader

    buf = QBuffer()
    buf.setData(data)
    buf.open(QIODevice.OpenModeFlag.ReadOnly)
    reader = QImageReader(buf, b"png" if data.startswith(b"\x89") else b"jpeg")
    reader.setAutoDetectImageFormat(False)
    reader.setAutoTransform(True)
    size = reader.size()
    if (
        size.isEmpty()
        or size.width() * size.height() > 20_000_000
        or max(size.width(), size.height()) > 10000
    ):
        return False
    pic = reader.read()
    if pic.isNull():
        return False
    if max(pic.width(), pic.height()) > 1600:
        pic = pic.scaled(
            1600,
            1600,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
    pic = pic.convertToFormat(QImage.Format.Format_RGB32)
    if pic.isNull():
        return False
    clean = QImage(
        pic.constBits(), pic.width(), pic.height(), pic.bytesPerLine(), pic.format()
    )
    return clean.save(str(path), "JPEG", 90)


def _tag(text, limit):
    if not isinstance(text, str) or "\0" in text:
        raise ValueError("Invalid metadata")
    # Cut only at UTF-8 boundaries, before escaping for ffmetadata.
    return (
        text[:limit]
        .replace("\r\n", "\n")
        .replace("\r", "\n")
        .encode()[:limit]
        .decode(errors="ignore")
    )


def _metadata(path, markers, rate):
    with path.open("w", encoding="utf8", newline="\n") as f:
        f.write(";FFMETADATA1\n")
        for name, start, end in markers:
            text = "".join(("\\" if ch in "\\;#=\n" else "") + ch for ch in name)
            f.write(
                f"[CHAPTER]\nTIMEBASE=1/{rate}\nSTART={start}\nEND={end}\ntitle={text}\n"
            )


def _stream(command, parts, log):
    # A file instead of stderr=PIPE avoids deadlock while stdin is busy.
    with (
        log.open("w+b") as err,
        subprocess.Popen(command, stdin=subprocess.PIPE, stderr=err) as proc,
    ):
        try:
            assert proc.stdin is not None
            with proc.stdin as pipe:
                for part, expected in parts:
                    with part.open("rb") as src:
                        shutil.copyfileobj(src, pipe, 128 * 1024)
                        if src.tell() != expected:
                            raise RuntimeError(
                                f"PCM size changed during encoding: {part}"
                            )
        except BrokenPipeError:
            if not proc.wait():
                raise
        except BaseException:
            proc.kill()
            raise
        if proc.wait():
            err.seek(max(0, err.tell() - 4096))
            raise RuntimeError("ffmpeg: " + err.read().decode(errors="replace"))


def _check_boxes(dest):
    # ffprobe can still report valid durations for a truncated final moov.
    # Skip payloads, including extended-size mdat boxes for books over 4 GiB.
    required = {b"ftyp", b"moov", b"mdat"}
    length = dest.stat().st_size
    with dest.open("rb") as src:
        while (start := src.tell()) < length:
            size = int.from_bytes(src.read(4), "big")
            kind = src.read(4)
            header = 8
            if size == 1:
                size = int.from_bytes(src.read(8), "big")
                header = 16
            if size < header or start + size > length:
                raise RuntimeError("Invalid or truncated MP4 box")
            required.discard(kind)
            src.seek(start + size)
    if required:
        raise RuntimeError("Incomplete MP4 container")


def _verify(dest, markers, samples, rate, attached, title, author, language):
    _check_boxes(dest)
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_streams",
            "-show_format",
            "-show_chapters",
            "-of",
            "json",
            str(dest),
        ],
        check=False,
        capture_output=True,
        timeout=60,
    )
    if result.returncode or result.stderr:
        raise RuntimeError("ffprobe: " + result.stderr[-4096:].decode(errors="replace"))
    try:
        info = json.loads(result.stdout)
        container = info["format"]
        tags = container["tags"]
        if (
            "mp4" not in container["format_name"].split(",")
            or int(container["size"]) != dest.stat().st_size
            or tags.get("title", "") != title
            or tags.get("album", "") != title
            or tags.get("artist", "") != author
        ):
            raise ValueError("unexpected container or metadata")
        (audio,) = [s for s in info["streams"] if s["codec_type"] == "audio"]
        video = [s for s in info["streams"] if s["codec_type"] == "video"]
        if (
            audio["codec_name"] != "aac"
            or audio["channels"] != 1
            or int(audio["sample_rate"]) != rate
            or audio["tags"].get("language", "und") != language
        ):
            raise ValueError("unexpected audio")
        # MP4 rounds edit lists to milliseconds. AAC frame padding can add
        # time, but should never mask a missing frame at the end of a book.
        for track in (audio, container):
            duration = float(track["duration"])
            if not (
                duration > 0
                and -0.002 <= duration - samples / rate <= 1024 / rate + 0.002
            ):
                raise ValueError("unexpected duration")
        if len(video) != int(attached) or any(
            not s["disposition"]["attached_pic"] for s in video
        ):
            raise ValueError("unexpected cover")
        for c, (name, start, end) in zip(info["chapters"], markers, strict=True):
            if (
                c.get("tags", {}).get("title", "") != name
                or not abs(float(c["start_time"]) - start / rate) <= 0.0011
                or not abs(float(c["end_time"]) - end / rate) <= 0.0011
            ):
                raise ValueError(f"chapter mismatch at sample {start}")
    except (ValueError, KeyError, TypeError) as exc:
        raise RuntimeError(f"ffprobe verification failed: {exc}") from exc


def encode(
    parts: list[Path],
    rate: int,
    markers: list[tuple[str, int, int]],
    title: str,
    author: str,
    lang: str,
    cover: bytes | None,
    kbps: int,
    normalize: bool,
    output: Path,
) -> None:
    if output.suffix.lower() != ".m4b":
        raise ValueError("Expected .m4b output")
    if os.path.lexists(output):
        raise FileExistsError(output)
    if (
        type(rate) is not int
        or not 8000 <= rate <= 96000
        or type(kbps) is not int
        or not 8 <= kbps <= 320
    ):
        raise ValueError("Invalid PCM rate or AAC bitrate")
    samples = 0
    inputs = []
    for part in parts:
        if not part.is_file():
            raise ValueError(f"Not a PCM file: {part}")
        size = part.stat().st_size
        if size % 2:
            raise ValueError("Incomplete PCM sample")
        samples += size // 2
        inputs.append((part, size))
    if not samples:
        raise ValueError("Empty PCM")
    # Keep repeated global tags within OS command-line limits. The MP4 Nero
    # chapter atom uses a single byte for title length even for UTF-8.
    title = _tag(title, 4096)
    author = _tag(author, 4096)
    markers = [(_tag(name, 255), a, b) for name, a, b in markers]
    previous = 0
    for name, a, b in markers:
        if type(a) is not int or type(b) is not int or not previous <= a < b <= samples:
            raise ValueError("Invalid chapter")
        previous = b
    language = {"es": "spa", "en": "eng"}.get(lang, "und")
    with tempfile.TemporaryDirectory(dir=output.parent) as folder:
        work = Path(folder).absolute()
        meta = work / "chapters.txt"
        dest = work / "audio.m4b"
        _metadata(meta, markers, rate)
        command = [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-xerror",
            "-f",
            "s16le",
            "-ar",
            str(rate),
            "-ac",
            "1",
            "-i",
            "pipe:0",
            "-f",
            "ffmetadata",
            "-i",
            str(meta),
        ]
        art = work / "cover.jpg"
        attached = _cover(cover, art)
        if attached:
            command += [
                "-f",
                "image2pipe",
                "-c:v",
                "mjpeg",
                "-i",
                str(art),
                "-map",
                "2:v",
                "-c:v",
                "copy",
                "-disposition:v",
                "attached_pic",
            ]
        # loudnorm may emit non-finite samples for very short silence.
        if normalize:
            command += [
                "-af",
                f"apad=pad_dur=0.2,loudnorm=I=-18:TP=-2:LRA=11,aeval='if(isnan(val(0))+isinf(val(0)),0,val(0))':c=mono,aresample={rate},atrim=end_sample={samples},asetpts=N/SR/TB",
            ]
        command += [
            "-map",
            "0:a",
            "-map_chapters",
            "1",
            "-metadata",
            "title=" + title,
            "-metadata",
            "artist=" + author,
            "-metadata",
            "album=" + title,
            "-metadata:s:a:0",
            "language=" + language,
            "-c:a",
            "aac",
            "-ac",
            "1",
            "-ar",
            str(rate),
            "-b:a",
            f"{kbps}k",
            "-f",
            "mp4",
            str(dest),
        ]
        _stream(command, inputs, work / "errors")
        _verify(dest, markers, samples, rate, attached, title, author, language)
        # Publish without replacing a concurrent writer.
        publish(dest, output)


def publish(source, target):
    """Exclusive publication, including on volumes without hard links."""
    import errno

    try:
        os.link(source, target)
    except OSError as exc:
        if exc.errno not in (
            errno.EPERM,
            errno.ENOSYS,
            errno.EOPNOTSUPP,
            errno.EXDEV,
            errno.EINVAL,
        ):
            raise
        # Reserve exclusively; never truncate an existing audiobook.
        with target.open("xb"):
            pass
        try:
            os.replace(source, target)
        except OSError:
            target.unlink(missing_ok=True)
            raise
