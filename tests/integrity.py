"""Check saved search ranges and the rendered model index without a browser."""

import csv
import json
import re
import shutil
import subprocess
import sys
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

root = Path(__file__).resolve().parents[1]
results = root / "results"
sys.path.insert(0, str(root / "src"))
from audit import compare


def load(p):
    return json.loads(p.read_text())


class Markup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []

    def handle_starttag(self, tag, attrs):
        if "id" in dict(attrs):
            self.ids.append(dict(attrs)["id"])


def main():
    completed = 0
    for cfgfile in sorted((results / "runs").glob("*/config.json")):
        folder = cfgfile.parent
        cfg = load(cfgfile)
        if not (folder / "summary.json").exists():
            print("Pending scan", folder.name)
            continue
        summary = load(folder / "summary.json")
        with (folder / "candidates.csv").open() as file:
            total = 0
            counts = Counter()
            prev = None
            for row in csv.DictReader(file):
                estimate = int(row["estimate"])
                assert prev is None or estimate <= prev
                prev = estimate
                counts[int(row["seed"])] += 1
                total += 1
        assert total == summary["candidates"]
        index = 0
        probes = 0
        with (folder / "metrics.csv").open() as file:
            for row in csv.DictReader(file):
                seed = cfg["first"] + index
                assert seed == int(row["seed"])
                assert counts[seed] == int(row["hits"])
                probes += int(row["probes"])
                index += 1
        assert index == cfg["count"] == summary["seeds"]
        assert probes == summary["probes"]
        if (folder / "targets.json").exists():
            for d in load(folder / "targets.json"):
                assert (results / "checks" / d / "result.json").is_file()
        completed += 1
    print(f"{completed} scan ledgers validated")
    for p in (results / "checks").glob("*/repeat/result.json"):
        old = p.parents[1]
        r = load(p)
        expected = r.get("geometryMatches")
        compare(old / "blocks.tsv.gz", load(old / "result.json"), p.parent / "blocks.tsv.gz", r)
        assert r["geometryMatches"] == expected
    html = (root / "Islands.html").read_text()
    assert "__SKYDATA__" not in html and "__SKYMESH__" not in html
    mark = Markup()
    mark.feed(html)
    assert len(mark.ids) == len(set(mark.ids))
    script = html.split("<script>", 1)[1].split("</script>", 1)[0]
    for name in re.findall(r'\$\(["\x27]([A-Za-z0-9_-]+)["\x27]\)', script):
        assert name in mark.ids, name
    data = json.JSONDecoder().raw_decode(script.split("const log = ", 1)[1])[0]
    for model in data["models"]:
        file = root / model["path"] / "result.json"
        record = load(file)
        assert model["coreBlocks"] == record["coreBlocks"]
        assert record["strictStatus"] == "isolated" and record["status"] == "detached"
        assert model["repeat"] != "changed"
    if shutil.which("node"):
        subprocess.run(["node", "--check"], input=script, text=True, check=True)
        subprocess.run(
            ["node", str(root / "tests/mesh.cjs")],
            cwd=root,
            input=json.dumps(data),
            text=True,
            stdout=subprocess.DEVNULL,
            check=True,
        )
    print(f"{len(data['models'])} viewer records validated")


if __name__ == "__main__":
    main()
