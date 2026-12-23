"""Compare two equal-budget shortlists and avoid double-counting the same island."""

import csv
import hashlib
import json


def read(file):
    return json.loads(file.read_text())


def compare_runs(root, a, b):
    results = root / "results"
    base = results / "runs"
    paths = [base / a, base / b]
    if any(p.resolve().parent != base.resolve() for p in paths):
        raise ValueError("Choose two run names inside results/runs")
    configs = [read(p / "config.json") for p in paths]
    for key in ("first", "count", "x", "z", "radius"):
        if configs[0][key] != configs[1][key]:
            raise ValueError("The runs need the same seeds and area")
    sides = []
    keys = []
    for d, cfg in zip(paths, configs, strict=True):
        summary = read(d / "summary.json")
        with (d / "candidates.csv").open() as handle:
            candidates = list(csv.DictReader(handle))
        if (d / "targets.json").exists():
            targets = read(d / "targets.json")
        else:
            n = read(d / "complete.json")["checked"]
            targets = ["_".join(row[k] for k in ("seed", "x", "y", "z")) for row in candidates[:n]]
        if not targets:
            raise ValueError("Verify a shortlist in both runs first")
        keys.append(targets)
        sides.append(
            {
                "run": d.name,
                "step": cfg["step"],
                "mode": cfg["mode"],
                "scoutWorkerSeconds": summary["workerSeconds"],
                "candidates": len(candidates),
            }
        )
    n = min(map(len, keys))
    found = []
    for side, targets in zip(sides, keys, strict=True):
        scores = {}
        for name in targets[:n]:
            folder = results / "checks" / name
            if folder.resolve().parent != (results / "checks").resolve():
                raise ValueError("Invalid target path")
            r = read(folder / "result.json")
            if r.get("strictStatus") != "isolated":
                continue
            rep = folder / "repeat/result.json"
            if rep.exists() and not read(rep)["geometryMatches"]:
                continue
            key = (r["seed"], r["geometrySHA256"])
            scores[key] = r["coreBlocks"]
        side["strictIslands"] = len(scores)
        side["largest"] = max(scores.values(), default=0)
        side["atLeast150k"] = sum(s >= 150000 for s in scores.values())
        side["ranked"] = [
            {"seed": seed, "blocks": scores[(seed, h)]}
            for seed, h in sorted(scores, key=scores.get, reverse=True)
        ]
        found.append(set(scores))
    result = {
        "first": str(configs[0]["first"]),
        "seeds": configs[0]["count"],
        "shortlistLength": n,
        "overlap": len(found[0] & found[1]),
        "runs": sides,
    }
    out = results / (
        "comparison-" + hashlib.sha256((a + "|" + b).encode()).hexdigest()[:8] + ".json"
    )
    out.write_text(json.dumps(result, indent=2) + "\n")
    for side in sides:
        print(
            f"{side['step']}-block grid · {side['strictIslands']} verified in top {n} · best {side['largest']:,} · {side['scoutWorkerSeconds']:.2f} scout worker-seconds"
        )
    print(f"{result['overlap']} shared islands. Details in {out.relative_to(root)}")
