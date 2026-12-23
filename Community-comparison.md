# How large is the Skyhunt island?

**287,490 connected terrain blocks** on seed `2612224967`. The largest of seven publicly shared examples measured here came in at **122,412**. The Skyhunt island has **2.35 times** as many connected terrain blocks. This sample cannot establish an all-time record.

## Default Overworld · Java Edition 26.3 · December 16, 2026

Each row measures one formation at the listed interior point. The links credit the seed posts. The counts are our own measurements in Java 26.3, even where the original post used a different version. The windswept savanna seed was posted for Bedrock. Only its Java reconstruction is scored here.

| Source | Seed | Interior X Y Z | First count | Repeat | Terrain positions |
|---|---|---|---:|---:|---|
| **Skyhunt** | `2612224967` | `-896 144 1280` | 287,490 | 287,490 | Same |
| [Floating mountain village](https://www.reddit.com/r/minecraftseeds/comments/1q0wp2w/spawn_on_this_massive_floating_mountain_with_a/) | `1621002679115808744` | `-24 176 0` | 122,412 | 122,412 | Same |
| [Floating islands outside spawn](https://www.reddit.com/r/minecraftseeds/comments/1bwx1e9/1201_floating_islands_outside_spawn_seed/) | `-7412514088288567875` | `96 144 224` | 91,426 | 91,426 | Same |
| [Windswept savanna](https://www.reddit.com/r/minecraftseeds/comments/1ryexsj/weird_floating_island/) | `3692812126203314826` | `-16 176 64` | 68,868 | 68,868 | Same |
| [Floating island village](https://www.reddit.com/r/minecraftseeds/comments/1ol6buu/floating_island_village/) | `8888921922911294267` | `0 220 0` | 44,333 | 44,333 | Same |
| [Mega Taiga Cove](https://www.reddit.com/r/minecraftseeds/comments/11u0vww/mega_taiga_cove_with_large_floating_islands_seed/) | `11297487` | `80 112 160` | 42,821 | 42,821 | Same |
| [Aether Village](https://www.reddit.com/r/minecraftseeds/comments/1s3y7bi/the_closest_we_can_get_to_an_aether_village/) | `-214726972146453730` | `-32 240 16` | 23,033 | 23,033 | Same |
| [Above a swamp hut](https://www.reddit.com/r/minecraftseeds/comments/1qc5pde/spawn_on_a_floating_island_above_a_very_tall/) | `9008314688190571890` | `12 192 -4` | 19,415 | 19,415 | Same |

## How to check the comparison

We generated each seed twice with structures enabled and no custom data packs. The first run loaded chunks as needed. The second loaded the area in reverse order. **Same** means both generations had identical terrain coordinates. Vegetation and individual block materials can vary.

We counted the largest single group of terrain blocks touching face to face. The material list in `src/Measure.java` excludes logs, leaves and most building blocks. A separate check rejected paths to Y 63, including paths through trees, buildings, edges or corners. Air, water and lava do not form connections in this test.

The comparison covers specific examples located through public posts. It does not rank every island on any seed or cover private finds. The 300,000-block goal is a personal target.

[Download the counts, block inventories and recount code](Community-evidence.zip). Extract the archive and run `python3 src/audit.py` in its folder with Python 3.12 or newer. This independently checks volumes from saved blocks. Checking isolation requires regenerating the surrounding world in Minecraft.
