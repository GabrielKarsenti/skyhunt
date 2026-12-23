"""Re-count terrain from the saved block inventory without starting Minecraft."""

import gzip
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

SRC = Path(__file__).resolve().parent
definition = (
    (SRC / "Measure.java").read_text().split("NATURAL = Set.of((", 1)[1].split(".split", 1)[0]
)
TERRAIN = set("".join(re.findall(r'"([^"]*)"', definition)).split())
if "grass_block" not in TERRAIN or "stone" not in TERRAIN:
    raise RuntimeError("Cannot read terrain whitelist")


def geometry(path, result):
    """Hash sorted terrain coordinates and validate the material counts."""
    digest = hashlib.sha256()
    counts = Counter()
    with gzip.open(path, "rb") as f:
        if f.readline() != b"x\ty\tz\tblock\n":
            raise ValueError("Unknown block inventory format")
        for row in f:
            xyz, kind = row.rstrip().rsplit(b"\t", 1)
            k = kind.decode("ascii")
            counts[k] += 1
            if k in TERRAIN:
                digest.update(xyz + b"\n")
    if counts != result["counts"] or sum(counts[k] for k in TERRAIN) != result["terrainBlocks"]:
        raise ValueError(f"Invalid material counts for {path}")
    return digest.hexdigest()


def compare(old_path, old, new_path, new):
    new["matches"] = False
    new["geometryMatches"] = False
    if new["status"] != "detached":
        return
    new["matches"] = (
        hashlib.sha256(old_path.read_bytes()).digest()
        == hashlib.sha256(new_path.read_bytes()).digest()
    )
    new["geometryMatches"] = geometry(old_path, old) == geometry(new_path, new) and all(
        new[k] == old[k]
        for k in (
            "strictStatus",
            "coreBlocks",
            "terrainBlocks",
            "seed",
            "anchor",
            "version",
            "preset",
        )
    )


def recount(directory):
    """Use a separately implemented coordinate packing and flood fill."""
    r = json.loads((directory / "result.json").read_text())
    if r["status"] != "detached":
        return
    path = directory / "blocks.tsv.gz"
    if r.get("sha256") and r["sha256"] != hashlib.sha256(path.read_bytes()).hexdigest():
        raise ValueError("File hash mismatch")
    geometry(path, r)
    remaining = set()
    with gzip.open(path, "rt") as rows:
        next(rows)
        for line in rows:
            x, y, z, kind = line.strip().split("\t")
            if kind in TERRAIN:
                remaining.add((int(x) << 40) + (int(z) << 12) + int(y))
    if len(remaining) != r["terrainBlocks"]:
        raise ValueError("Duplicate terrain coordinates")
    biggest = 0
    while remaining:
        stack = [remaining.pop()]
        size = 0
        while stack:
            p = stack.pop()
            size += 1
            for d in (-1, 1, -4096, 4096, -(1 << 40), 1 << 40):
                if p + d in remaining:
                    remaining.remove(p + d)
                    stack.append(p + d)
        biggest = max(biggest, size)
    if biggest != r["coreBlocks"]:
        raise ValueError(f"Component mismatch at {directory} ({biggest})")
    print(f"{r['seed']} · {biggest:,} terrain blocks confirmed")


if __name__ == "__main__":
    for result in sorted((SRC.parent / "results/checks").rglob("result.json")):
        recount(result.parent)
