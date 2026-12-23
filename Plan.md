# The 300,000-block hunt

**Aim for a single naturally generated floating island containing at least 300,000 connected terrain blocks.** Use Java Edition 26.3, the normal Overworld, structures on and no custom data packs. This is a personal milestone. There is no authoritative public record established here.

[Open the island explorer](Islands.html) · [See the best find](results/lead.png) · [Read the technical guide](README.md)

## First session

1. Open the explorer and compare the two largest finds. Use **Underside** and **Terrain only** to separate a large rock formation from its trees. The viewer isolates the component. It does not show the ground below it.
2. Visit seed **2612224967** in a fresh Creative world with commands enabled. Use the two commands below, in order. Check the large opening and fly beneath the formation. Save one screenshot showing ground clearance and another with F3 visible. Keep the screenshots with the seed, exact game version and coordinates.
3. Double-click **Start Hunt.command**. It resumes an interrupted run or searches the next 32,768 seeds. Leave Terminal open until the results message. Reopen **Islands.html** and select **Latest checks**. Control-C pauses the job. On the test Mac the scout took 41 seconds, followed by roughly another minute of verification and report generation. Runtime depends on load.

```text
/gamemode spectator
/tp @s -920 250 1084 0 18
```

## Starting leaderboard

| Seed | Connected terrain | Median gap below | Viewing command |
|---|---:|---:|---|
| 2612224967 | 287,490 | 79 blocks | `/tp @s -920 250 1084 0 18` |
| 2612236293 | 281,969 | 93 blocks | `/tp @s -980 267 393 0 18` |
| 2612284000 | 221,286 | 95 blocks | `/tp @s -1650 245 2988 0 18` |
| 11297487 · [Taiga Cove](https://www.reddit.com/r/minecraftseeds/comments/11u0vww/mega_taiga_cove_with_large_floating_islands_seed/) | 42,821 | 44 blocks | `/tp @s 97 204 14 0 18` |
| -214726972146453730 · [Aether Village](https://www.reddit.com/r/minecraftseeds/comments/1s3y7bi/the_closest_we_can_get_to_an_aether_village/) | 23,033 | 157 blocks | `/tp @s -7 270 -108 0 18` |

Both leaders had matching terrain coordinates when regenerated in reverse chunk order. Individual block types and vegetation varied. The third result and the references are single checks in this leaderboard. [First measurement](results/checks/2612224967_-896_144_1280/result.json) · [Second generation](results/checks/2612224967_-896_144_1280/repeat/result.json)

The three main batches covered 180,224 distinct consecutive seeds, from 2612160000 through 2612340223. They returned 60,905 coarse estimates. The top 12, 8 and 5 from the three batches were checked, along with two earlier pilot finds and two community references. That yielded 27 qualifying search finds and two references. One failed initial point was recovered using a deeper point in the same formation. The full measurements include the failure. The scout sampled locations within ±4,096 blocks of the origin on each axis. These results cannot establish a world record, a global maximum, an event probability or a spawn location.

## Where the advantage might come from

A terrain factor close to 0.625 can allow solid material well above an air gap. The search looks for these zones first, follows the disconnected shape on a coarse lattice and spends Minecraft generation time on a few finalists. The CPU optimization uses an existing gradient table in the source library. The specialized part is the combination of filtering, connectivity, candidate ranking, and independent checking.

On 256 separate benchmark seeds, the wide search and the reference search produced the same 118 estimates. Median single-worker time was 1.32 seconds versus 3.81 seconds, about 2.9 times faster. This measures our own implementations on this Mac. The reference still samples a sparse grid. The benchmark gives no comparison against private hunters. [Timing evidence](results/benchmark.json)

The choice of grid spacing matters more than raw speed. On 2,048 test seeds, the 16-block grid found 43 estimates of at least 50,000 blocks. The 32-block grid found 42 of them and the 64-block grid found 19. The 64-block grid produced the most of these candidates per worker-minute, while the 32-block grid covered nearly all of them. Only four estimates cleared 100,000, too few to extrapolate to 300,000. [Grid evidence](results/grid.json)

## Which default won the field test?

I scanned the same **8,192 additional worlds** at both spacings. For each pass I took the top eight estimates and measured them with Minecraft, reusing checks at identical coordinates. Five verified islands appeared on both shortlists.

| Spacing | Scout elapsed time | Estimated candidates | Passed both checks in top eight | Best measured volume |
|---|---:|---:|---:|---:|
| 64 blocks | 9.7 s | 2,845 | 7 | 192,884 |
| 32 blocks | 29.7 s | 10,386 | 6 | 192,884 |

The same seed, 8200001285, won both passes. I would keep 64 as the default when searching many worlds. For a small area, 32 makes more sense because it can pick up islands the wider grid misses. This one comparison cannot settle which setting wins at record scale. [Paired results](results/comparison-ce012b85.json)

The main runs and this comparison together cover **188,416 distinct world seeds** and produced **35 distinct qualifying search finds**, plus the two public references. Benchmark-only ranges and repeated seed visits are excluded from that seed count. Only the shortlisted estimates were checked.

## Next three experiments

| Session | Run | Decision |
|---|---|---|
| 1 · Establish a repeatable baseline | Run the launcher three times on fresh ranges. Record the largest confirmed volume and how many exceed 150,000 for each batch. | If a result beats 287,490, check its repeat folder first. If it reaches 300,000, move to the evidence checklist. |
| 2 · Test what the sparse grid misses | Run the paired commands below. They revisit the same 8,192 worlds at two resolutions. Check the best eight estimates from each. | Compare distinct islands by terrain hash. Inspect new finds above 150,000 from the 32-block pass. Compare their number with the extra worker time. |
| 3 · Pick a category | Use 64-block spacing to cover new worlds. Use 32-block spacing for a restricted area or a seed you care about. | If volume stalls, score the largest island with a median gap of 100 or more. Keep that leaderboard separate. Before paying for GPUs, seek comparable results under the same version and rules. |

Run the paired commands from this folder. They use an explicit range separate from the starter batches. The two jobs intentionally overlap.

```sh
./hunt scan --first 8300000000 --count 8192 --step 64 --verify 8
./hunt scan --first 8300000000 --count 8192 --step 32 --verify 8
```

After each command, copy the run name printed in Terminal. Compare the checked shortlists with `./hunt compare FIRST_RUN SECOND_RUN`. To inspect the comparison already completed, use

```sh
./hunt compare 8200000000_8192_64_868e6d81 8200000000_8192_32_e9e3f0ef
```

## Before calling a result a record

- Use the largest face-connected terrain count, **coreBlocks**. Require **strictStatus** to read **isolated** and the repeat's **geometryMatches** to be true. A tree, a village building or a diagonal connection to the ground disqualifies it. See [the scoring details](README.md).
- Keep the signed seed, interior point, both measurement files, block inventories and screenshots. Have someone else regenerate it in the same release. Confirm your camera view shows all sides. The camera commands were calculated. The one for seed 2612224967 has been tested in Minecraft 26.3 and points at the island. The others have not been tested in the game.
- Compare with other Java 26.3 default-generation finds using this exact metric. Ask the seedfinding community for larger examples, including any unpublished benchmarks. Until then describe it as the largest found in this search.

The [evidence ZIP](Island-2612224967_-896_144_1280.zip) contains the leading island's two inventories, measurements, preview, source and checksums. It excludes usernames, local logs and game files. To create the same kind of archive for a new leader after a successful repeat, use `./hunt proof SEED X Y Z` with the interior point.

A useful question for [Minecraft@Home](https://github.com/MinecraftAtHome) or [r/minecraftseeds](https://www.reddit.com/r/minecraftseeds/) would be “Has anyone measured a larger fully detached island in default Java 26.3? I counted 287,490 face-connected terrain blocks on seed 2612224967 near X -896, Y 144, Z 1280. I also checked for paths to Y 63 through edges and corners, including trees and structures. I’d like to compare seeds under the same rules.”
