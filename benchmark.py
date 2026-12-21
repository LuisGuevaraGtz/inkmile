"""Generate and independently decode synthetic books. No network access."""

import argparse
import io
import json
import subprocess
import threading
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import psutil
from PIL import Image, ImageDraw
import core
import voices
import mux

SAMPLES = {
    "es_MX-ald-medium": (
        "El faro",
        "# La costa\n\nAl amanecer, el mar parecía una sábana azul. Desde la carretera vimos las primeras luces del puerto.\n\n# Una señal\n\nCuando llegamos al faro, una campana sonó tres veces. ¿Quién habría subido hasta allí?",
    ),
    "en_US-ljspeech-medium": (
        "The lighthouse",
        "# The coast\n\nAt dawn, the sea looked like a blue sheet. We saw the first lights of the harbor from the road.\n\n# A signal\n\nWhen we reached the lighthouse, a bell rang three times. Who had climbed all the way up there?",
    ),
}


def cover():
    im = Image.new("RGB", (600, 600), "#162e4b")
    d = ImageDraw.Draw(im)
    d.ellipse((220, 95, 480, 355), "#ffb55c")
    d.rectangle((0, 330, 600, 600), "#16878a")
    for y in range(355, 600, 45):
        d.line((250, y, 460, y), fill="#ffca7d", width=5)
    d.polygon([(0, 345), (180, 300), (260, 440), (0, 515)], "#14243a")
    d.polygon([(108, 320), (130, 155), (165, 155), (185, 320)], "white")
    d.rectangle((119, 125, 175, 158), "#ffd277")
    d.polygon([(105, 125), (147, 90), (190, 125)], "#e36646")
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


def bench(root, key, dest, kbps, threads):
    title, text = SAMPLES[key]
    out = {}
    proc = psutil.Process()
    peak = []
    done = threading.Event()

    def monitor():
        while not done.wait(0.05):
            group = [proc] + proc.children(recursive=True)
            try:
                peak.append(sum(p.memory_info().rss for p in group))
            except psutil.NoSuchProcess:
                pass

    def timed(name, fn):
        def run(*args, **kwargs):
            t = time.perf_counter()
            value = fn(*args, **kwargs)
            out[name] = time.perf_counter() - t
            return value

        return run

    with TemporaryDirectory() as tmp:
        path = Path(tmp) / (title + ".md")
        path.write_text(text, "utf8")
        store = core.Store(Path(tmp))
        i = store.add(path)
        opts = dict(
            voice=key,
            speed=1,
            threads=threads,
            kbps=kbps,
            dest=str(dest),
            chapter=1200,
            paragraph=350,
            normalize=False,
            rules={},
        )

        def load(_, *args):
            return voices_load(root, *args)

        voices_load = voices.load
        art = cover()
        threading.Thread(target=monitor, daemon=True).start()
        proc.cpu_percent()
        t = time.perf_counter()
        book = timed("extract_s", store.prepare)(i)
        book.update(author="InkMile", cover=art)
        store.edit(i, book)
        with (
            patch.object(voices, "load", timed("load_s", load)),
            patch.object(mux, "encode", timed("encode_s", mux.encode)),
        ):
            store.run(i, opts, threading.Event())
        out["total_s"] = time.perf_counter() - t
        out["cpu_parent_pct"] = proc.cpu_percent()
        done.set()
        out["peak_tree_MiB"] = max(peak) / 2**20
        out["synthesis_and_io_s"] = out["total_s"] - sum(
            out[k] for k in ["extract_s", "load_s", "encode_s"]
        )
        out["temp_pcm_bytes"] = sum(p.stat().st_size for p in Path(tmp).rglob("*.pcm"))
        result = Path(store.get(i)["output"])
        out["bytes"] = result.stat().st_size
        info = json.loads(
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
                    result,
                ]
            )
        )
        assert len(info["chapters"]) == 2 and any(
            s["disposition"]["attached_pic"] for s in info["streams"]
        )
        assert info["format"]["tags"]["artist"] == "InkMile"
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-xerror",
                "-i",
                result,
                "-map",
                "0:a",
                "-f",
                "null",
                "-",
            ],
            check=True,
        )
        out["audio_s"] = float(info["format"]["duration"])
        out["rtf"] = out["total_s"] / out["audio_s"]
        out["min_per_hour"] = 60 * out["rtf"]
        return {k: round(v, 4) for k, v in out.items()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--kbps", type=int, default=64)
    args = parser.parse_args()
    print(
        json.dumps(
            {
                key: bench(args.root, key, args.dest, args.kbps, args.threads)
                for key in SAMPLES
            },
            indent=2,
        )
    )
