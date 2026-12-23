"""A local, resumable floating island search for Minecraft Java 26.3."""

import argparse
import csv
import fcntl
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from audit import compare, geometry

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / ".build"
RESULTS = ROOT / "results"
RUNS = RESULTS / "runs"
CHECKS = RESULTS / "checks"
HEADER = "seed,estimate,x,y,z,minX,minY,minZ,maxX,maxY,maxZ,factor"
METRICS = "seed,probes,passed,densitySamples,traces,hits,seconds"
BASE = 2612160000
CONTROLS = [(-214726972146453730, -32, 240, 16), (11297487, 80, 112, 160)]
SHARD = 64


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(data, encoding="utf-8")
    tmp.replace(path)


def save(path, obj):
    write(path, json.dumps(obj, indent=2) + "\n")


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_id():
    digest = hashlib.sha256()
    for file in sorted(
        [
            *ROOT.glob("src/*.cpp"),
            *ROOT.glob("src/*.java"),
            *ROOT.glob("vendor/terrain/*.[ch]"),
            *ROOT.glob("vendor/terrain/tables/*.h"),
            ROOT / "build.sh",
        ]
    ):
        digest.update(file.read_bytes())
    return digest.hexdigest()


def ensure_build():
    stamp = BUILD / "stamp"
    code = source_id()
    if (
        not stamp.exists()
        or stamp.read_text() != code
        or not all(
            (BUILD / f).exists()
            for f in ("java_path", "classpath", "scout", "Measure.class", "Vanilla.class")
        )
        or (BUILD / "classpath").read_text().strip().split(":")[-1] != str(BUILD)
        or not Path((BUILD / "java_path").read_text().strip()).exists()
    ):
        print("Compiling the scout and checking Minecraft Java 26.3…")
        subprocess.run(["./build.sh"], check=True)
        write(stamp, code)
    return code


def scout(first, count, cfg):
    cmd = [
        str(BUILD / "scout"),
        str(first),
        str(count),
        *map(str, [cfg["x"], cfg["z"], cfg["radius"], cfg["step"], cfg["factor"]]),
    ]
    env = os.environ.copy()
    env.pop("SKY_REFERENCE", None)
    env.pop("SKY_WIDE", None)
    env.pop("SKY_INTERIOR", None)
    if cfg.get("interior"):
        env["SKY_INTERIOR"] = "1"
    if cfg["mode"] == "wide":
        env["SKY_WIDE"] = "1"
    if cfg["mode"] == "reference":
        env["SKY_REFERENCE"] = "1"
    p = subprocess.run(cmd, check=False, env=env, text=True, capture_output=True)
    if p.returncode != 0:
        raise RuntimeError(f"Scout failed {p.returncode}: {p.stderr[-800:]}")
    stats = list(csv.reader(io.StringIO(p.stderr)))
    if [int(row[0]) for row in stats] != list(range(first, first + count)) or sum(
        int(row[5]) for row in stats
    ) != len(p.stdout.splitlines()):
        raise RuntimeError("Incomplete scout response")
    return p.stdout, p.stderr


def part(path, first, count, cfg):
    if path.exists():
        return
    hits, stat = scout(first, count, cfg)
    save(path, {"first": first, "count": count, "hits": hits, "stat": stat})


def finalize(directory, hits, stat, cfg, elapsed):
    candidates = sorted(hits.splitlines(), key=lambda line: (-int(line.split(",")[1]), line))
    lines = stat.splitlines()
    data = [s.split(",") for s in lines]
    if [int(s[0]) for s in data] != list(range(cfg["first"], cfg["first"] + cfg["count"])) or sum(
        int(s[5]) for s in data
    ) != len(candidates):
        raise RuntimeError("Incomplete run")
    write(directory / "candidates.csv", HEADER + "\n" + "".join(s + "\n" for s in candidates))
    write(directory / "metrics.csv", METRICS + "\n" + stat)
    summary = {
        "seeds": len(data),
        "probes": sum(int(s[1]) for s in data),
        "passed": sum(int(s[2]) for s in data),
        "candidates": len(candidates),
        "workerSeconds": round(sum(float(s[6]) for s in data), 3),
        "wallSeconds": elapsed,
    }
    save(directory / "summary.json", summary)
    print(f"{summary['probes']:,} horizontal probes · {len(candidates):,} preliminary candidates")


def scan(directory, cfg, workers):
    if (directory / "summary.json").exists():
        return
    if cfg["nativeId"] != source_id():
        raise RuntimeError("The search code changed. Start a new scan to avoid mixing algorithms.")
    parts = directory / "parts"
    parts.mkdir(exist_ok=True)
    todo = []
    for i in range(0, cfg["count"], SHARD):
        todo.append((parts / f"{i:09d}.json", cfg["first"] + i, min(SHARD, cfg["count"] - i)))
    started = time.monotonic()
    resumed = any(path.exists() for path, *_ in todo)
    done = 0
    last = started
    # Only a small block of work per process. Completed shards survive Ctrl-C.
    pool = ThreadPoolExecutor(max_workers=workers)
    try:
        futures = {pool.submit(part, path, seed, n, cfg): n for path, seed, n in todo}
        for future in as_completed(futures):
            future.result()
            done += futures[future]
            now = time.monotonic()
            if now - last > 5 or done == cfg["count"]:
                print(
                    f"{done:,} / {cfg['count']:,} seeds saved · {now - started:.1f}s this session"
                )
                last = now
    finally:
        pool.shutdown(wait=True, cancel_futures=True)
    records = [read(p) for p, *_ in todo]
    finalize(
        directory,
        "".join(r["hits"] for r in records),
        "".join(r["stat"] for r in records),
        cfg,
        None if resumed else round(time.monotonic() - started, 3),
    )
    for path, *_ in todo:
        path.unlink()
    parts.rmdir()


def key(target):
    return "_".join(map(str, target))


def verify(target, repeat=False):
    if (
        not -(1 << 63) <= target[0] < (1 << 63)
        or not 64 <= target[2] <= 317
        or max(abs(target[1]), abs(target[3])) > 29999000
    ):
        raise ValueError("Use a signed 64-bit seed, Y 64–317, and points within the world border.")
    output = CHECKS / key(target)
    previous = output / "result.json"
    if not repeat and previous.exists():
        return read(previous)
    extension = []
    if repeat:
        if not previous.exists() or read(previous)["status"] != "detached":
            raise ValueError("Repeat needs a previously measured detached island.")
        old = read(previous)
        extension = [old["min"][0], old["min"][2], old["max"][0], old["max"][2]]
        output = output / "repeat"
    print(f"{'Repeating' if repeat else 'Checking'} {target[0]} at {tuple(target[1:])}…")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=BUILD) as scratch:
        tmp = Path(scratch)
        with (tmp / "vanilla.log").open("w") as log:
            p = subprocess.run(
                ["./vanilla.sh", "Measure", *map(str, target), str(tmp), *map(str, extension)],
                check=False,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
        if p.returncode != 0 or not (tmp / "result.json").exists():
            shutil.copy(tmp / "vanilla.log", BUILD / "last-error.log")
            raise RuntimeError("Minecraft failed. See .build/last-error.log")
        r = read(tmp / "result.json")
        if r["seed"] != str(target[0]) or r["anchor"] != list(target[1:]):
            raise RuntimeError("Verifier returned different coordinates")
        if r["status"] == "detached":
            r["sha256"] = sha(tmp / "blocks.tsv.gz")
            r["geometrySHA256"] = geometry(tmp / "blocks.tsv.gz", r)
            print(
                f"  {r['coreBlocks']:,} contiguous terrain blocks · 26-neighbour test {r['strictStatus']}"
            )
        else:
            print("  Excluded:", r["status"])
        if repeat:
            compare(previous.parent / "blocks.tsv.gz", old, tmp / "blocks.tsv.gz", r)
            print(
                f"  Terrain geometry identical: {r['geometryMatches']} · material inventory identical: {r['matches']}"
            )
        r["nativeId"] = source_id()
        output.mkdir(exist_ok=True)
        for name in ["blocks.tsv.gz", "vanilla.log"]:
            if (tmp / name).exists():
                (tmp / name).replace(output / name)
        save(output / "result.json", r)
        if repeat and not r["geometryMatches"]:
            print(
                "Different geometry after regenerating. Excluded from the viewer. Inspect the repeat folder."
            )
        return r


def check_best(directory, n):
    targets = []
    cfg = read(directory / "config.json")
    with (directory / "candidates.csv").open() as handle:
        for index, row in enumerate(csv.DictReader(handle)):
            if index >= n:
                break
            t = tuple(int(row[k]) for k in ["seed", "x", "y", "z"])
            r = verify(t)
            if r["status"] == "empty_anchor":
                # Retry only the same estimated component. Keep the original failure.
                retry = {**cfg, "x": t[1], "z": t[3], "radius": 0, "interior": True}
                hits, _ = scout(t[0], 1, retry)
                for alt in csv.DictReader(io.StringIO(HEADER + "\n" + hits)):
                    if all(
                        row[k] == alt[k]
                        for k in ("minX", "minY", "minZ", "maxX", "maxY", "maxZ", "estimate")
                    ):
                        other = tuple(int(alt[k]) for k in ["seed", "x", "y", "z"])
                        if other != t:
                            print(
                                "Original point was air. Checking a deeper point in the same estimate."
                            )
                            verify(other)
                            t = other
                        break
            targets.append(t)
    save(directory / "targets.json", [key(t) for t in targets])
    if n:
        ranked = sorted(
            (read(p) for p in CHECKS.glob("*/result.json")), key=lambda r: -r["coreBlocks"]
        )
        for r in ranked:
            if r.get("strictStatus") != "isolated":
                continue
            lead = (int(r["seed"]), *r["anchor"])
            repeat_path = CHECKS / key(lead) / "repeat/result.json"
            if repeat_path.exists():
                if read(repeat_path)["geometryMatches"]:
                    break
                continue
            if lead in targets[:n]:
                print("Rechecking a new leader with reverse chunk order.")
                if verify(lead, True)["geometryMatches"]:
                    break
            else:
                break
    return targets


def all_runs():
    return [(p.parent, read(p)) for p in sorted(RUNS.glob("*/config.json"))]


def campaign(args):
    if args.command == "resume":
        directory = RUNS / args.run
        if directory.resolve().parent != RUNS.resolve():
            raise ValueError("Invalid run name")
        cfg = read(directory / "config.json")
    else:
        start = args.first
        if start is None:
            unfinished = [d.name for d, c in all_runs() if not (d / "complete.json").exists()]
            if unfinished:
                print("Continuing", unfinished[0])
                args.command = "resume"
                args.run = unfinished[0]
                return campaign(args)
            start = max(
                [BASE, *[c["first"] + c["count"] for _, c in all_runs() if c.get("automatic")]]
            )
        if not (
            1 <= args.count <= 1_000_000 and -(1 << 63) <= start and start + args.count <= 1 << 63
        ):
            raise ValueError("Use 1 to 1,000,000 signed 64-bit seeds.")
        if (
            args.step < 4
            or args.step % 4
            or not 0 <= args.radius <= 65536
            or args.radius // args.step > 512
            or max(abs(args.x), abs(args.z)) + args.radius > 29999000
            or not 63 <= args.factor <= 1000
        ):
            raise ValueError("Invalid area, factor, or step. See ./hunt scan --help")
        cfg = {
            "first": start,
            "count": args.count,
            "automatic": args.first is None,
            "x": args.x,
            "z": args.z,
            "radius": args.radius,
            "step": args.step,
            "factor": args.factor,
            "mode": args.mode,
            "nativeId": source_id(),
        }
        name = f"{start}_{args.count}_{args.step}_{hashlib.sha256(json.dumps(cfg, sort_keys=True).encode()).hexdigest()[:8]}"
        directory = RUNS / name
        if (directory / "config.json").exists() and read(directory / "config.json") != cfg:
            raise RuntimeError("Run ID collision")
        save(directory / "config.json", cfg)
    print(f"Run {directory.name} · resume with ./hunt resume {directory.name}")
    scan(directory, cfg, args.workers)
    targets = check_best(directory, args.verify)
    prior = directory / "complete.json"
    checked = len(targets)
    if prior.exists():
        checked = max(checked, read(prior)["checked"])
    save(prior, {"checked": checked})
    qualified = [read(CHECKS / key(t) / "result.json") for t in targets]
    qualified = [
        r
        for r in qualified
        if r.get("strictStatus") == "isolated"
        and (
            not (CHECKS / key((r["seed"], *r["anchor"])) / "repeat/result.json").exists()
            or read(CHECKS / key((r["seed"], *r["anchor"])) / "repeat/result.json")[
                "geometryMatches"
            ]
        )
    ]
    if qualified:
        best = max(qualified, key=lambda r: r["coreBlocks"])
        print(f"This batch · {best['coreBlocks']:,} blocks · seed {best['seed']} · {best['view']}")


def main():
    os.chdir(ROOT)
    os.nice(8)
    cmd = argparse.ArgumentParser(description=__doc__)
    sub = cmd.add_subparsers(dest="command", required=True)
    run = sub.add_parser("scan", help="Start a search, or finish an interrupted automatic search")
    run.add_argument(
        "--first", type=int, help="Initial seed. Omit for the next unused automatic range."
    )
    run.add_argument("--count", type=int, default=32768)
    run.add_argument("--x", type=int, default=0)
    run.add_argument("--z", type=int, default=0)
    run.add_argument(
        "--radius", type=int, default=4096, help="Square half-width in blocks. Up to 512 steps."
    )
    run.add_argument(
        "--step", type=int, default=64, help="Probe interval in blocks. Multiple of 4."
    )
    run.add_argument(
        "--factor", type=int, default=92, help="Maximum terrain factor times 100. Use 63–1000."
    )
    run.add_argument("--mode", choices=["wide", "fast", "reference"], default="wide")
    resume = sub.add_parser("resume", help="Resume a run or verify more of its shortlist")
    resume.add_argument("run")
    for p in (run, resume):
        p.add_argument("--workers", type=int, default=4, choices=range(1, 9))
        p.add_argument("--verify", type=int, default=5, help="Number of leading estimates to check")
    for name in ("verify", "repeat", "proof"):
        p = sub.add_parser(
            name,
            help="Export a local ZIP with two measurements"
            if name == "proof"
            else "Check a point in a fresh world"
            + (" with reversed chunk order" if name == "repeat" else ""),
        )
        p.add_argument("target", type=int, nargs=4, metavar=("SEED", "X", "Y", "Z"))
    pair = sub.add_parser("compare", help="Compare two checked shortlists on the same range")
    pair.add_argument("runs", nargs=2)
    sub.add_parser("benchmark", help="Compare three filters and two gradient calculations")
    sub.add_parser("grid", help="Compare four grid spacings on 2,048 seeds")
    sub.add_parser("report", help="Rebuild the local results viewer")
    sub.add_parser("test", help="Run local geometry and scout tests")
    sub.add_parser("controls", help="Measure both community reference seeds")
    args = cmd.parse_args()
    if getattr(args, "verify", 0) < 0:
        cmd.error("--verify must be nonnegative")
    for d in [BUILD, RUNS, CHECKS]:
        d.mkdir(parents=True, exist_ok=True)
    with (BUILD / "lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError("Another Skyhunt run is active. Let it finish first.") from None
        if args.command == "proof":
            from proof import bundle

            bundle(ROOT, args.target)
            return
        if args.command == "compare":
            from compare import compare_runs

            compare_runs(ROOT, *args.runs)
            return
        if args.command != "report":
            ensure_build()
        if args.command in {"benchmark", "grid"}:
            script = "benchmark.py" if args.command == "benchmark" else "grid_test.py"
            subprocess.run([sys.executable, "-u", str(ROOT / "src" / script)], check=True)
            return
        if args.command == "test":
            subprocess.run(["./tests/run.sh"], check=True)
            return
        if args.command == "controls":
            for t in CONTROLS:
                verify(t)
        if args.command in {"scan", "resume"}:
            campaign(args)
        if args.command in {"verify", "repeat"}:
            verify(args.target, args.command == "repeat")
        from report import render

        render(ROOT)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nPaused. Finished shards are saved. Use ./hunt scan to continue.")
        sys.exit(130)
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as err:
        sys.exit(str(err))
