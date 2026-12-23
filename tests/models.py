"""Build an independent set of mesh fixtures from the block inventories."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from audit import TERRAIN
from report import pack

models = []
for p in sorted(Path("results/checks").glob("*/result.json")):
    r = json.loads(p.read_text())
    if r["status"] == "detached":
        models.append({**r, **pack(p.parent / "blocks.tsv.gz", r)})
models.sort(key=lambda m: -m["coreBlocks"])
print(json.dumps({"models": models, "terrain": sorted(TERRAIN)}))
