"""Compare both queue queries on the same synthetic fixture, no models needed."""

import json
import statistics
import tempfile
import time
import tracemalloc
from core import Store


def profile(fn):
    timings = []
    for _ in range(11):
        start = time.perf_counter()
        rows = fn()
        timings.append((time.perf_counter() - start) * 1000)
        assert len(rows) == 20
        del rows
    tracemalloc.start()
    fn()
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return {
        "median_ms": round(statistics.median(timings), 4),
        "peak_python_bytes": peak,
    }


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as root:
        store = Store(root)
        for i in range(20):
            store.edit(
                store.add(str(i)),
                dict(
                    title=str(i),
                    lang="",
                    author="",
                    warnings=[],
                    cover=bytes(256 * 1024),
                    chapters=[dict(title="Intro", text="El horizonte. " * 40000)],
                ),
            )
        print(
            json.dumps(
                {
                    name: profile(getattr(store, name))
                    for name in ("rows", "summaries")
                    if hasattr(store, name)
                },
                indent=2,
            )
        )
