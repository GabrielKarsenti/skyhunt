"""Bundle a repeat-checked result and the offline recount code. Local output only."""

import hashlib
import json
import zipfile

from audit import TERRAIN, compare, recount


def bundle(root, target):
    key = "_".join(map(str, target))
    folder = root / "results/checks" / key
    before = json.loads((folder / "result.json").read_text())
    after = json.loads((folder / "repeat/result.json").read_text())
    if before.get("strictStatus") != "isolated":
        raise ValueError("The initial island did not pass both tests.")
    for d in (folder, folder / "repeat"):
        recount(d)
    compare(folder / "blocks.tsv.gz", before, folder / "repeat/blocks.tsv.gz", after)
    if not after["geometryMatches"]:
        raise ValueError("Repeat failed to reproduce the terrain geometry.")
    where = " ".join(map(str, target))
    text = f"""Skyhunt  •  Minecraft Java Edition 26.3
Default Overworld  /  structures enabled  /  no custom data packs

Seed                 {target[0]}
Interior X Y Z       {" ".join(map(str, target[1:]))}
Contiguous terrain   {before["coreBlocks"]:,} blocks
Terrain SHA-256      {before["geometrySHA256"]}

In a new 26.3 world with commands enabled, switch to Spectator and try
{before["view"]}

The bounding box in result.json includes plants and trees. In both fresh
worlds the terrain coordinate set and largest component size agreed. Plant
placement or materials can vary. This is a measured find in a limited
search. No global record is asserted.

RECOUNT THE SAVED BLOCKS
Unzip, enter the folder containing this file, and run

python3 src/audit.py

This needs Python 3.12 or newer and only the standard library. The program
checks the inventory digests and counts, removes decorations and measures
the largest face-connected terrain component. The text inventory in each
gzip file has four tab-separated fields, X, Y, Z and block ID. Rows are
sorted by Y, Z, X. Hash only the first three tab-separated fields and a
single LF for each terrain row to reproduce the coordinate digest.

CHECK ISOLATION IN MINECRAFT
The block list describes the island, so the surrounding space must be
checked separately by regeneration. The included Java source runs the
normal world generator from an installed copy of the game. The first
generation explores chunks on demand. The second preloads chunks in
reverse order before measuring again. Air, water and lava do not form
connections. Even a corner path from the component through other blocks
to Y 63 fails the strict check. Stopping at a verifier limit also fails.

On macOS with JDK 26, jq and a standard Java 26.3 installation, run

bash build.sh java
mkdir -p local-test
bash vanilla.sh Measure {where} "$PWD/local-test"

The local-test folder receives a new measurement. No game binaries or
account details are in this package. The preview, if included, uses
illustrative colors and one cube per recorded block.
"""
    parts = {
        "Read me.txt": text.encode(),
        "terrain.txt": ("\n".join(sorted(TERRAIN)) + "\n").encode(),
    }
    for item in (
        "src/Measure.java",
        "src/Vanilla.java",
        "src/audit.py",
        "build.sh",
        "vanilla.sh",
        "LICENSE",
    ):
        parts[item] = (root / item).read_bytes()
    for suffix in ("result.json", "blocks.tsv.gz", "repeat/result.json", "repeat/blocks.tsv.gz"):
        parts[f"results/checks/{key}/{suffix}"] = (folder / suffix).read_bytes()
    if key == "2612224967_-896_144_1280":
        parts["Preview.png"] = (root / "results/lead.png").read_bytes()
    parts["SHA256SUMS.txt"] = "".join(
        f"{hashlib.sha256(b).hexdigest()}  {name}\n" for name, b in parts.items()
    ).encode()
    out = root / f"Island-{key}.zip"
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for name, content in parts.items():
            z.writestr(f"Island-{key}/{name}", content)
    print("Created", out.name)
