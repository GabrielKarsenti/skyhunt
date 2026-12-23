"""Compare overlapping coarse and fine search grids on the same worlds."""

import os
from concurrent.futures import ThreadPoolExecutor
from time import monotonic

from hunt import RESULTS, ROOT, ensure_build, save, scout


def sample(pair):
    first, step = pair
    rows, stats = scout(
        first, 64, {"mode": "wide", "step": step, "x": 0, "z": 0, "radius": 4096, "factor": 92}
    )
    return (rows, sum(float(r.split(",")[6]) for r in stats.splitlines()))


def experiment():
    os.chdir(ROOT)
    os.nice(12)
    ensure_build()
    start = 20261216000
    count = 2048
    groups = {}
    summary = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        for step in (64, 48, 32, 16):
            before = monotonic()
            outputs = list(pool.map(sample, [(i, step) for i in range(start, start + count, 64)]))
            elapsed = monotonic() - before
            groups[step] = {}
            for rows, _ in outputs:
                for row in rows.splitlines():
                    cells = row.split(",")
                    groups[step][(cells[0], *cells[5:11])] = int(cells[1])
            summary[step] = {
                "candidates": len(groups[step]),
                "wallSeconds": round(elapsed, 3),
                "workerSeconds": round(sum(s for _, s in outputs), 3),
            }
            print(step, summary[step], flush=True)
    for step, found in groups.items():
        for level in (10000, 50000, 100000, 150000):
            selected = {k for k, v in found.items() if v >= level}
            baseline = {k for k, v in groups[16].items() if v >= level}
            summary[step][str(level)] = {
                "candidates": len(selected),
                "matched16": len(selected & baseline),
                "perWorkerMinute": round(len(selected) * 60 / summary[step]["workerSeconds"], 2),
            }
    save(
        RESULTS / "grid.json",
        {
            "first": str(start),
            "count": count,
            "radius": 4096,
            "matchedBy": "seed and coarse bounding box",
            "steps": summary,
        },
    )


if __name__ == "__main__":
    experiment()
