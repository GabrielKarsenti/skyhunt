"""Paired CPU benchmark and grid-resolution sensitivity. No Minecraft or downloads needed."""

import csv
import hashlib
import os
import statistics
import subprocess
import tempfile
import time
from pathlib import Path

from hunt import BUILD, RESULTS, ROOT, ensure_build, save


def benchmark():
    os.chdir(ROOT)
    ensure_build()
    source = ROOT / "vendor/terrain/noise.c"
    with tempfile.TemporaryDirectory(dir=BUILD) as d:
        path = Path(d)
        switch = path / "switch"
        old = source.read_text().replace("#if 1 // Skyhunt", "#if 0 // Skyhunt", 1)
        if old == source.read_text():
            raise ValueError("Unexpected gradient implementation")
        (path / "noise.c").write_text(old)
        flags = ["-O3", "-ffp-contract=off", "-fwrapv", "-Ivendor/terrain"]
        subprocess.run(
            ["clang", *flags, "-c", str(path / "noise.c"), "-o", str(path / "noise.o")], check=True
        )
        objects = [
            str(BUILD / (name + ".o"))
            for name in ("generator", "layers", "biomenoise", "biomes", "terrainnoise")
        ]
        subprocess.run(
            [
                "clang++",
                "-std=c++20",
                *flags,
                "src/scout.cpp",
                *objects,
                str(path / "noise.o"),
                "-o",
                str(switch),
            ],
            check=True,
        )

        def timed(mode, first, count, step, radius):
            env = os.environ.copy()
            for key in ("SKY_REFERENCE", "SKY_WIDE"):
                env.pop(key, None)
            if mode in ("wide", "switch"):
                env["SKY_WIDE"] = "1"
            if mode == "reference":
                env["SKY_REFERENCE"] = "1"
            t = time.perf_counter()
            proc = subprocess.run(
                [
                    str(switch if mode == "switch" else BUILD / "scout"),
                    str(first),
                    str(count),
                    "0",
                    "0",
                    str(radius),
                    str(step),
                    "92",
                ],
                env=env,
                capture_output=True,
                text=True,
                check=True,
            )
            elapsed = time.perf_counter() - t
            rows = list(csv.reader(proc.stdout.splitlines()))
            hits = {(r[0], *r[5:11]): int(r[1]) for r in rows}
            print(mode, step, round(elapsed, 3), len(rows), "estimates", flush=True)
            return elapsed, hits, hashlib.sha256(proc.stdout.encode()).hexdigest()

        first = 20261216000
        count = 256
        times = {m: [] for m in ["reference", "fast", "wide", "switch"]}
        hits = {}
        hashes = {}
        for iteration in range(3):
            order = list(times)
            for mode in order[iteration:] + order[:iteration]:
                elapsed, hits[mode], digest = timed(mode, first, count, 64, 4096)
                if hashes.setdefault(mode, digest) != digest:
                    raise ValueError("Nondeterministic scout results")
                times[mode].append(round(elapsed, 4))
        if hashes["switch"] != hashes["wide"]:
            raise ValueError("Changing the gradient calculation changed outputs")
        coarse = hits["wide"]
        fine = timed("wide", first, count, 16, 4096)[1]
        sensitivity = []
        for threshold in [512, 10000, 25000, 50000, 100000]:
            subset = {k for k, n in fine.items() if n >= threshold}
            sensitivity.append(
                {
                    "minEstimate": threshold,
                    "fine": len(subset),
                    "alsoAt64": len(subset.intersection(coarse)),
                }
            )
        out = {
            "first": str(first),
            "count": count,
            "radius": 4096,
            "factor": 0.92,
            "step": 64,
            "seconds": times,
            "median": {m: statistics.median(v) for m, v in times.items()},
            "candidates": {m: len(v) for m, v in hits.items()},
            "sharedWithReference": {
                m: len(set(v).intersection(hits["reference"])) for m, v in hits.items()
            },
            "rawOutputSha256": hashes,
            "sensitivity": sensitivity,
        }
        save(RESULTS / "benchmark.json", out)
        print(out["median"], sensitivity)


if __name__ == "__main__":
    os.nice(12)
    benchmark()
