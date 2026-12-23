"""Generate a self-contained viewer from the measured block lists."""

import base64
import csv
import gzip
import hashlib
import io
import json

from audit import TERRAIN


def pack(path, row):
    # Linear runs in the proof's y/z/x sort order. No external assets.
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != row["sha256"]:
        raise ValueError("Block file changed: " + str(path))
    palette = ["air", *sorted(row["counts"])]
    codes = {name: i for i, name in enumerate(palette)}
    if len(codes) > 255:
        raise ValueError("Palette too large")
    sx, sy, sz = [b - a + 1 for a, b in zip(row["min"], row["max"], strict=True)]
    x0, y0, z0 = row["min"]
    buf = bytearray()

    def run(length, kind):
        if length <= 0:
            return
        buf.append(kind)
        while length >= 128:
            buf.append(128 + (length & 127))
            length >>= 7
        buf.append(length)

    last = -1
    size = kind = 0
    for line in gzip.decompress(raw).decode().splitlines()[1:]:
        x, y, z, name = line.split("\t")
        index = ((int(y) - y0) * sz + int(z) - z0) * sx + int(x) - x0
        val = codes[name]
        if index <= last or index >= sx * sy * sz:
            raise RuntimeError("Bad block coordinates")
        if index != last + 1 or kind != val:
            run(size, kind)
            run(index - last - 1, 0)
            size = 0
            kind = val
        size += 1
        last = index
    run(size, kind)
    return {"data": base64.b64encode(buf).decode(), "palette": palette, "dims": [sx, sy, sz]}


def render(root):
    results = root / "results"
    paths = sorted((results / "checks").glob("*/result.json"))
    rows = []
    controls = {"-214726972146453730": "Aether Village", "11297487": "Taiga Cove"}
    for p in paths:
        r = json.loads(p.read_text())
        r["path"] = str(p.parent.relative_to(root))
        r["modified"] = p.stat().st_mtime
        r["source"] = controls.get(r["seed"], "Search")
        rep = p.parent / "repeat/result.json"
        if rep.exists():
            repeat = json.loads(rep.read_text())
            r["repeat"] = (
                "identical"
                if repeat.get("matches") and repeat.get("geometryMatches")
                else ("geometry" if repeat.get("geometryMatches") else "changed")
            )
        else:
            r["repeat"] = "unchecked"
        rows.append(r)
    rows.sort(key=lambda r: -r["coreBlocks"])
    cols = [
        "seed",
        "anchor",
        "coreBlocks",
        "terrainBlocks",
        "connectedBlocks",
        "status",
        "strictStatus",
        "repeat",
        "medianGap",
        "maxGap",
        "biome",
        "view",
        "source",
        "path",
    ]
    buf = io.StringIO()
    writer = csv.DictWriter(buf, cols, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    (results / "measured.csv").write_text(buf.getvalue())
    eligible = []
    seen = set()
    for r in rows:
        if (
            r["status"] != "detached"
            or r.get("strictStatus") != "isolated"
            or r["repeat"] == "changed"
        ):
            continue
        key = (r["seed"], r["geometrySHA256"])
        if key not in seen:
            eligible.append(r)
            seen.add(key)
    selected = [r for r in eligible if r["source"] == "Search"][:18] + [
        r for r in eligible if r["source"] != "Search"
    ]
    recent = sorted([r for r in eligible if r["source"] == "Search"], key=lambda r: -r["modified"])[
        :8
    ]
    selected.extend(r for r in recent if r not in selected)
    for r in selected:
        r.update(pack(root / r["path"] / "blocks.tsv.gz", r))
    runs = []
    for p in sorted((results / "runs").glob("*/summary.json")):
        cfg = json.loads((p.parent / "config.json").read_text())
        summary = json.loads(p.read_text())
        runs.append(
            {"name": p.parent.name, "start": str(cfg["first"]), "auto": cfg["automatic"], **summary}
        )
    payload = {
        "models": selected,
        "runs": runs,
        "checked": len(rows),
        "eligible": len(eligible),
        "terrain": sorted(TERRAIN),
    }
    template = (
        (root / "src/view.html")
        .read_text()
        .replace("__SKYMESH__", (root / "src/mesh.js").read_text())
    )
    html = template.replace(
        "__SKYDATA__", json.dumps(payload, separators=(",", ":")).replace("</", "<\\/")
    )
    tmp = root / ".build/view.tmp"
    tmp.write_text(html)
    tmp.replace(root / "Islands.html")
    print(
        f"{len(eligible)} distinct islands passed the strict check. Open Islands.html to explore."
    )
    if selected:
        r = selected[0]
        print(
            f"Largest shown · {r['coreBlocks']:,} terrain blocks · seed {r['seed']} · {r['view']}"
        )
