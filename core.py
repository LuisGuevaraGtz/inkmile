"""Single-worker queue. SQLite commits refer only to fully written PCM files."""

import contextlib
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import time
import uuid
import wave
from tempfile import TemporaryDirectory
import extractors
import voices
import mux


def digest(data):
    return hashlib.sha256(data).hexdigest()


def segments(text, rules):
    for word, replacement in rules.items():
        if word.strip() and replacement.strip():
            text = re.sub(
                r"(?<!\w)" + re.escape(word) + r"(?!\w)", lambda _: replacement, text
            )
    text = " ".join(text.split())
    i = 0
    while i < len(text):
        end = i + 360
        if end < len(text):
            boundary = max(text.rfind(x, i + 80, end) for x in (". ", "! ", "? ", "; "))
            if boundary < 0:
                boundary = text.rfind(" ", i, end)
            if boundary >= i:
                end = boundary + 1
        chunk = text[i:end].strip()
        if chunk:
            yield chunk
        i = end


def space(folder, needed=0):
    if shutil.disk_usage(folder).free < needed + 32 * 1024**2:
        raise OSError("Espacio insuficiente / Not enough disk space")


def preview(root, settings):
    key = settings["voice"]
    speak = voices.load(root, key, settings["speed"], settings["threads"])
    text = (
        "Era temprano. Desde la ventana, el mar parecía un espejo."
        if voices.CATALOG[key]["lang"] == "es"
        else "It was early. From the window, the sea looked like a mirror."
    )
    path = root / "preview.wav"
    with wave.open(str(path), "wb") as f:
        f.setparams((1, 2, speak.rate, 0, "NONE", ""))
        f.writeframes(speak(text))
    return path


class Store:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        with self.db() as db:
            db.executescript("""CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,pos INTEGER,path TEXT,status TEXT,progress INTEGER DEFAULT 0,detail TEXT DEFAULT '',output TEXT DEFAULT '',book TEXT,cover BLOB,settings TEXT DEFAULT '{}',elapsed REAL DEFAULT 0,source TEXT DEFAULT '',samples INTEGER DEFAULT 0,total INTEGER DEFAULT 0);
   CREATE TABLE IF NOT EXISTS chunks(job TEXT,idx INTEGER,signature TEXT,checksum TEXT,frames INTEGER,PRIMARY KEY(job,idx));
   UPDATE jobs SET status='paused' WHERE status IN ('extracting','running','finishing');""")

    @contextlib.contextmanager
    def db(self):
        with (
            contextlib.closing(
                sqlite3.connect(self.root / "jobs.sqlite", timeout=15)
            ) as db,
            db,
        ):
            db.row_factory = sqlite3.Row
            yield db

    def rows(self):
        with self.db() as db:
            return [
                self.decode(r) for r in db.execute("SELECT * FROM jobs ORDER BY pos")
            ]

    @staticmethod
    def decode(row):
        data = dict(row)
        data["settings"] = json.loads(data["settings"])
        cover = data.pop("cover")
        if data["book"]:
            data["book"] = dict(json.loads(data["book"]), cover=cover)
        return data

    def get(self, i):
        with self.db() as db:
            return self.decode(
                db.execute("SELECT * FROM jobs WHERE id=?", (i,)).fetchone()
            )

    def update(self, i, **fields):
        # Field names only from internal keyword arguments.
        with self.db() as db:
            db.execute(
                "UPDATE jobs SET " + ",".join(k + "=?" for k in fields) + " WHERE id=?",
                (*fields.values(), i),
            )

    def add(self, path):
        i = uuid.uuid4().hex
        with self.db() as db:
            db.execute(
                "INSERT INTO jobs(id,pos,path,status) VALUES (?,(SELECT COALESCE(max(pos),0)+1 FROM jobs),?,'pending')",
                (i, str(path)),
            )
        return i

    def paste(self, text, title):
        from extractors.common import section

        if len(text) > 5_000_000:
            raise ValueError("Texto demasiado largo / Text too long")
        book = dict(
            title=title, author="", lang="", cover=None, warnings=[], chapters=[]
        )
        section(book, text)
        if not book["chapters"]:
            raise ValueError("Sin texto / No text")
        i = self.add(title + ".txt")
        self.edit(i, book)
        return i

    def move(self, i, delta):
        with self.db() as db:
            order = [r[0] for r in db.execute("SELECT id FROM jobs ORDER BY pos")]
            idx = order.index(i)
            order.insert(max(0, idx + delta), order.pop(idx))
            db.executemany("UPDATE jobs SET pos=? WHERE id=?", enumerate(order))

    def folder(self, i):
        return self.root / uuid.UUID(hex=i).hex

    def clean(self, i):
        if self.get(i)["status"] in ("running", "extracting", "finishing"):
            raise RuntimeError("Busy")
        with self.db() as db:
            db.execute("DELETE FROM chunks WHERE job=?", (i,))
        if self.folder(i).exists():
            shutil.rmtree(self.folder(i))

    def remove(self, i):
        self.clean(i)
        with self.db() as db:
            db.execute("DELETE FROM jobs WHERE id=?", (i,))

    def edit(self, i, book):
        data = dict(book)
        cover = data.pop("cover", None)
        self.update(
            i,
            book=json.dumps(data, ensure_ascii=False),
            cover=cover,
            status="ready",
            progress=0,
            detail=" · ".join(data.get("warnings", [])),
        )

    def prepare(self, i):
        row = self.get(i)
        if row["book"]:
            return row["book"]
        self.update(i, status="extracting")
        try:
            path = Path(row["path"])
            book = extractors.extract(str(path))
            with path.open("rb") as f:
                self.update(i, source=hashlib.file_digest(f, "sha256").hexdigest())
            self.edit(i, book)
            return book
        except Exception as e:
            self.update(i, status="error", detail=str(e))
            raise

    def run(self, i, settings, stop):
        start = time.monotonic()
        base = self.get(i)["elapsed"]

        def elapsed():
            return base + time.monotonic() - start

        try:
            book = self.prepare(i)
            self.update(
                i,
                settings=json.dumps(settings),
                status="running",
                progress=0,
                detail="",
            )
            result = self.convert(i, book, settings, stop, elapsed)
            if result:
                self.update(
                    i,
                    status="done",
                    output=str(result),
                    progress=100,
                    detail=" · ".join(book["warnings"]),
                    elapsed=elapsed(),
                )
            else:
                self.update(i, status="paused", elapsed=elapsed())
        except Exception as e:
            self.update(
                i, status="error", detail=str(e) or type(e).__name__, elapsed=elapsed()
            )
            raise

    def convert(self, i, book, s, stop, elapsed):
        folder = self.folder(i)
        folder.mkdir(mode=0o700, exist_ok=True)
        dest = Path(s["dest"]).resolve()
        dest.mkdir(parents=True, exist_ok=True)
        key = s["voice"]
        space(folder)
        space(dest)
        speak = voices.load(self.root, key, s["speed"], s["threads"])
        rate = speak.rate
        identity = (voices.fingerprint(key), s["speed"], rate)
        plan = []
        for c in book["chapters"]:
            paragraphs = [p for p in re.split(r"\n\s*\n", c["text"]) if p.strip()]
            pieces = []
            for p in paragraphs:
                chunks = list(segments(p, s["rules"]))
                pieces.extend(
                    (t, 0 if j < len(chunks) - 1 else s["paragraph"])
                    for j, t in enumerate(chunks)
                )
            if pieces:
                plan.append((c["title"] or book["title"], pieces))
        total = sum(len(parts) for _, parts in plan)
        if not total:
            raise ValueError("Sin texto / No text")
        self.update(i, total=total)
        parts = []
        markers = []
        frames = 0
        for title, pieces in plan:
            start = frames
            for j, (text, pause) in enumerate(pieces):
                if stop.is_set():
                    return None
                if j == len(pieces) - 1:
                    pause = s["chapter"] if len(parts) + 1 < total else 0
                index = len(parts)
                path = folder / f"{index:08}.pcm"
                sig = digest(json.dumps((identity, text, pause)).encode())
                with self.db() as db:
                    record = db.execute(
                        "SELECT * FROM chunks WHERE job=? AND idx=? AND signature=?",
                        (i, index, sig),
                    ).fetchone()
                if (
                    record
                    and path.is_file()
                    and path.stat().st_size == record["frames"] * 2
                    and digest(path.read_bytes()) == record["checksum"]
                ):
                    frames += record["frames"]
                else:
                    space(folder)
                    audio = speak(text)
                    if not audio or len(audio) % 2:
                        raise ValueError(f"Audio vacío / Empty audio: {index + 1}")
                    audio += bytes(2 * (rate * pause // 1000))
                    tmp = path.with_suffix(".tmp")
                    with tmp.open("wb") as f:
                        f.write(audio)
                        f.flush()
                        os.fsync(f.fileno())
                    tmp.replace(path)
                    frames += len(audio) // 2
                    with self.db() as db:
                        db.execute(
                            "INSERT OR REPLACE INTO chunks VALUES (?,?,?,?,?)",
                            (i, index, sig, digest(audio), len(audio) // 2),
                        )
                parts.append(path)
                self.update(
                    i,
                    progress=len(parts) * 98 // total,
                    detail=title,
                    samples=frames,
                    elapsed=elapsed(),
                )
            markers.append((title, start, frames))
        if stop.is_set():
            return None
        self.update(i, status="finishing", progress=99)
        space(dest, int(frames / rate * s["kbps"] * 140))
        name = (
            re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", book["title"]).strip(" .")[:60]
            or "Audio"
        )
        if re.match(r"(?i)^(con|prn|aux|nul|com\d|lpt\d)(\.|$)", name):
            name = "_" + name
        with TemporaryDirectory(dir=dest, prefix=".folivoz-") as directory:
            tmp = Path(directory) / "audio.m4b"
            mux.encode(
                parts,
                rate,
                markers,
                book["title"],
                book["author"],
                book.get("lang") or voices.CATALOG[key]["lang"],
                book.get("cover"),
                s["kbps"],
                s["normalize"],
                tmp,
            )
            if stop.is_set():
                return None
            for n in range(1, 10000):
                out = dest / (name + ("" if n == 1 else f" ({n})") + ".m4b")
                try:
                    from mux import publish

                    publish(tmp, out)
                except FileExistsError:
                    continue
                return out
            raise FileExistsError(name)
