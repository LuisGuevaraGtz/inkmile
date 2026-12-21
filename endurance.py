"""Real, opt-in sequential CPU benchmark with pause and recovery. No user files."""

import argparse
import json
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path
import core
from benchmark import cover


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("models", type=Path)
    parser.add_argument("--chapters", type=int, default=12)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        shutil.copytree(args.models / "voices", root / "voices")
        store = core.Store(root)
        path = root / "Viaje.md"
        passage = "La carretera seguía el curso del río. A lo lejos, entre los árboles, descubrimos una casa de piedra y un pequeño embarcadero. Nadie había vuelto a cruzar el puente desde aquel invierno."
        path.write_text(
            "\n\n".join(
                f"# Etapa {i + 1}\n\n" + "\n\n".join([passage] * 4)
                for i in range(args.chapters)
            ),
            encoding="utf8",
        )
        job = store.add(path)
        opts = dict(
            voice="en_US-ljspeech-medium",
            speed=1,
            threads=2,
            kbps=64,
            dest=str(root),
            chapter=1200,
            paragraph=350,
            normalize=True,
            rules={},
            auto_voice=True,
        )
        book = store.prepare(job)
        book.update(cover=cover(), author="FoliVoz")
        store.edit(job, book)
        stop = threading.Event()
        update = store.update

        def pause(i, **values):
            update(i, **values)
            if values.get("progress", 0) >= 28:
                stop.set()

        store.update = pause
        start = time.monotonic()
        store.run(job, opts, stop)
        assert store.get(job)["status"] == "paused"
        prior = {p: p.stat().st_mtime_ns for p in root.rglob("*.pcm")}
        assert prior
        stop.clear()
        store = core.Store(root)
        store.run(job, opts, stop)
        elapsed = time.monotonic() - start
        row = store.get(job)
        assert row["status"] == "done"
        assert row["settings"]["voice"] == "es_MX-ald-medium"
        assert all(p.stat().st_mtime_ns == stamp for p, stamp in prior.items())
        out = Path(row["output"])
        info = json.loads(
            subprocess.check_output(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-show_format",
                    "-show_chapters",
                    "-show_streams",
                    "-of",
                    "json",
                    out,
                ]
            )
        )
        assert len(info["chapters"]) == args.chapters
        assert [c["tags"]["title"] for c in info["chapters"]] == [
            f"Etapa {i + 1}" for i in range(args.chapters)
        ]
        assert any(s["disposition"]["attached_pic"] for s in info["streams"])
        duration = float(info["format"]["duration"])
        assert abs(duration - row["samples"] / 22050) < 0.06
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-xerror",
                "-i",
                out,
                "-map",
                "0:a",
                "-f",
                "null",
                "-",
            ],
            check=True,
        )
        print(
            json.dumps(
                dict(
                    chapters=args.chapters,
                    voice=row["settings"]["voice"],
                    fragments=row["total"],
                    reused=len(prior),
                    audio_s=duration,
                    wall_s=round(elapsed, 3),
                    rtf=round(elapsed / duration, 4),
                    bytes=out.stat().st_size,
                    pcm_bytes=sum(p.stat().st_size for p in root.rglob("*.pcm")),
                    full_decode=True,
                ),
                indent=2,
            )
        )


if __name__ == "__main__":
    main()
