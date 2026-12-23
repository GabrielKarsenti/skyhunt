# Skyhunt

By **Gabriel Karsenti** · [Explore the islands in 3D](https://gabrielkarsenti.github.io/skyhunt/)

[![Block model of a floating island with trees on top and stone cliffs below](results/lead.png)](https://gabrielkarsenti.github.io/skyhunt/)

**287,490 connected terrain blocks, fully detached from the ground.** Minecraft Java 26.3, seed `2612224967`, near X -896, Y 144, Z 1280. It is the largest island found in this search, 2.35 times the largest of [seven public examples](Community-comparison.md) measured the same way. It is not a claim to an all-time record. The picture above is a model drawn from the measured blocks. The screenshots [further down](#in-the-game) are from the game.

A local search for large, detached landmasses in the default Minecraft Java 26.3 Overworld. The native scout estimates promising locations. Minecraft generates the finalists inside disposable test worlds. The laptop needs no running game, network server, GPU rental or account credentials.

**Start here** — [Hunting plan](Plan.md) · [Interactive islands](https://gabrielkarsenti.github.io/skyhunt/) · [All measurements](results/measured.csv)

## In the game

[![The whole floating island in Minecraft, with trees on top and stone cliffs hanging over the sea](screenshots/1-island.jpg)](screenshots/1-island.jpg)

| Open air underneath | Coordinates and seed |
|---|---|
| [![Sky visible between the underside of the island and the sea, with waterfalls running down](screenshots/2-gap.jpg)](screenshots/2-gap.jpg) | [![The island with the F3 screen showing Minecraft 26.3, the position and seed 2612224967](screenshots/3-coordinates-and-seed.jpg)](screenshots/3-coordinates-and-seed.jpg) |
| Waterfalls run from the island to the sea. Under the scoring rule, plain water does not count as a connection. | Unmodified Minecraft 26.3, seen from `/tp @s -920 250 1084 0 18` in spectator mode. |

## Run one batch on this Mac

1. Double-click **Start Hunt.command** in Finder. Terminal shows progress. By default it runs four low-priority workers on the next 32,768 seeds and checks the five largest estimates in Minecraft one at a time. A new leader gets a fresh generation in reverse chunk order.
2. When the search finishes, open **Islands.html** or reload an already open copy. Choose **Latest checks**. Click an island, drag the model, switch to **Underside**, and toggle **Terrain only**. The model uses the recorded blocks and simplified colors. The log includes up to 18 leading searches, eight recent searches and the two references, with duplicates removed. The CSV keeps all checks.
3. To pause, use Control-C in Terminal. Relaunch to continue. Complete groups of 64 seeds and finished measurements survive. An incomplete group gets recomputed. Closing the viewer has no effect on a running search. Everything stops after the batch. No scheduled jobs.

To visit a result, create a **new Creative world**, Java Edition **26.3**, default world type, structures on, commands on, no data packs. Paste the signed decimal seed into the World tab. Once in game use `/gamemode spectator`, then the viewer's `/tp` command. Allow time for terrain to load. A render distance of 16–20 chunks helps. The suggested view is a calculated camera position. The anchor is inside the island. Use the full decimal string, especially for long or negative seeds. Spreadsheet software can round long numbers.

## Terminal commands

Open Terminal in this folder and run

```sh
./hunt --help
```

| Goal | Command |
|---|---|
| Standard batch | `./hunt scan` |
| Smaller workload | `./hunt scan --count 1024 --workers 2 --verify 2` |
| Stick closer to the origin | `./hunt scan --radius 1024 --step 32 --count 8192 --verify 5` |
| Scout only | `./hunt scan --count 65536 --verify 0` |
| Expand the pilot to its top 20 estimates | `./hunt resume pilot --verify 20` |
| Search around a specific point | `./hunt scan --first 2612224967 --count 1 --x -896 --z 1280 --radius 256 --step 16 --verify 1` |
| Check an interior point | `./hunt verify 2612224967 -896 144 1280` |
| Independently regenerate that point | `./hunt repeat 2612224967 -896 144 1280` |
| Package a repeat-checked result | `./hunt proof 2612224967 -896 144 1280` |
| Compare two checked searches | `./hunt compare 8200000000_8192_64_868e6d81 8200000000_8192_32_e9e3f0ef` |
| Refresh the viewer from disk | `./hunt report` |
| Check geometry, flags, known seeds and saved counts | `./hunt test` |
| Rerun speed or spacing experiments | `./hunt benchmark` or `./hunt grid` |

Without `--first`, a pending run takes priority. The next automatic batch begins after the last automatic range. Custom ranges can overlap other ranges. A repeated identical scan reuses its saved shortlist. Resume a specific job by passing its directory name under `results/runs`. The verify count means the first N estimates in that job, including previous checks. A larger value extends the checked list. The default guard permits only one CLI job in a folder. If a search was interrupted after an algorithm change, start an explicit range under the new build or restore the previous source for the unfinished run.

## How it works

**Scout.** The C++ program samples a square centered on the requested coordinates, rounded down to multiples of four. The radius rounds down to a whole grid step. Coordinates are relative to world origin, not player spawn. An island can extend outside the probe square. Default spacing is 64 blocks. The fast path seeks a low terrain factor, where density changes less sharply with height above the reference surface. It tests erosion and continentalness on unshifted coordinates, then checks the shifted terrain factor at the surviving columns. In `wide` mode the first erosion calculation uses two octaves from each sampler. `fast` uses a looser erosion cutoff. `reference` skips the approximate climate screen but still uses the factor threshold. Values over 100 for `--factor` disable the preliminary screen. Factor 92 means 0.92.

The scout looks for estimated solid terrain above a lower air sample at Y 80, 96, …, 240. It follows adjoining solid samples on a 4 × 8 × 4 grid. It rejects connected paths to Y 64 and stops at 24,000 lattice points or 256 horizontal blocks from the anchor. Estimates multiply coarse point count by 128. They ignore most caves, fluids, vegetation and structures. They can be wrong in either direction. The upper density slide is approximated at Y 248. Very small components are skipped. No scan covers every point or every possible island, even in reference mode. The estimates do not measure event probabilities.

**Minecraft check.** The verifier reads the installed unmodified 26.3 client JAR and libraries. It loads the normal preset with structures enabled and bonus chest disabled through the game's test server classes. It requests FULL chunks on demand. It never binds a network listener, starts a play session, loads an existing world or simulates later player activity. The temporary world lives in a unique directory under the system temporary folder and is removed at exit. The source checks the requested seed. Measurements concern freshly generated blocks before gameplay.

**Scoring rule.** Starting at the candidate point, follow all six face neighbors except air, plain water and lava. A fence, building, tree or plant can therefore disqualify a location by connecting it to ground. Reject contact with Y 63. Reject unresolved components crossing the 512 × 512 horizontal window, ceiling guard at Y 318, 512-chunk cap or two-million-block cap. Isolated islands below sea level are outside the category. To score, remove materials outside the explicit list in [Measure.java](src/Measure.java) and count the largest remaining face-connected component. This is a material rule. It cannot establish the provenance of every stone or dirt block. Decoration alone cannot merge separate terrain scores.

A second flood follows all 26 neighbor directions including corners, without adding extra pieces to the score. Only `strictStatus = isolated` enters the viewer. A diagonal contact can lead to another floating fragment, so a nonzero contact count alone does not imply grounding. The gap is the number of intervening cells below each occupied column before a non-air, non-fluid block or the Y 63 cutoff. Median uses the upper middle column. Biome is read at the anchor. Dimensions cover all attached blocks, including trees.

**Proof.** Each check under `results/checks/SEED_X_Y_Z/` contains the result and generation log. For detached components it also holds a compressed TSV of coordinates and block identifiers sorted by Y, Z, X. `sha256` identifies the compressed inventory. `geometrySHA256` hashes tab-separated terrain coordinates, one line per position with a final newline. A repeat preloads the bounding rectangle plus a one-block margin in reverse X/Z chunk order. A matching shape requires identical terrain coordinate hashes, strict result, score, seed, anchor, version and preset. The separate inventory comparison catches block type and plant changes. A shape mismatch removes the result from the viewer. The independent Python audit checks the saved count and recomputes the largest connected component. It cannot see surrounding air, so ground isolation is tested inside Minecraft.

## Local requirements

Tested on an M1 Max with Apple Clang, a JDK 26, Minecraft Java 26.3, jq, uv and CPython 3.12. The verifier caps the Java heap at 4 GB. The Python code uses only the standard library. The wrapper uses the local uv cache in offline mode. The source references a pinned Minecraft client SHA-1 in [build.sh](build.sh). The game JAR, libraries and any world saves are excluded. If moving to another Mac, install the matching version with the Minecraft Launcher first. Use `SKY_MC` to override the Minecraft folder and `SKY_JDK` for the JDK home. Run `./build.sh` after changing either path. Warnings about JOML and Unsafe come from the game libraries on this JDK. Failure details are written to `.build/last-error.log`.

[Third-party sources and license](NOTICE.md) · [Benchmark](results/benchmark.json) · [Grid experiment](results/grid.json)

## Reproducing the figures

If a shortlisted point is air in Minecraft, the batch runner retries a point with more surrounding solid samples, only when the coarse bounding box and estimate match. The first rejection remains in the log. Direct point checks never move the requested coordinates.

The mesh tests require Node 22.15 or later for PNG export. To check the block counts that reach the renderer and export a new static view, run the following from this directory.

```sh
uv run --offline --frozen python tests/models.py | node tests/mesh.cjs results/preview.png
```

Use `uv run --offline --frozen python tests/integrity.py` to cross-check the scan ledgers, repeat measurements, viewer index and mesh data. Node is optional for these checks. The built-in tests use all stored measurements, so their runtime grows with the log. The launcher never uploads results or contacts other hunters. Share only the result folders you want to make public. Java logs may include local paths.
