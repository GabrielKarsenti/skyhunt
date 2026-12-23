# Sources and reproduction

Skyhunt is by Gabriel Karsenti. Copyright © 2026 Gabriel Karsenti for Skyhunt's own code. The third-party code listed below belongs to its authors.

This project includes the terrain code needed from [ZennithMc/SimpleSeedAnalyser](https://github.com/ZennithMc/SimpleSeedAnalyser/tree/9f74ea6fcb4215d229c93f0f3545e69a942d21c1/cubiomes_terrain), revision `9f74ea6fcb4215d229c93f0f3545e69a942d21c1`. Its repository ships the [GNU GPL v3](LICENSE) and a separate [MIT license for Cubitect's cubiomes](vendor/terrain/LICENSE_xpple_cubiomes). Both notices are included. Skyhunt's own code is provided under GPL v3. The only change inside the included vendor files enables the existing table-based gradient formula in noise.c on December 16, 2026. The unused upstream GUI, GPU and cave implementations are omitted.

The separate Java verifier uses Gabriel's installed game. No game code, game artwork, textures, launch credentials or game distribution is bundled. This is an independent local tool, unaffiliated with Mojang or Microsoft. The illustration and viewer use original colors and measured coordinates.

The reference seeds came from [estradying's Aether Village](https://www.reddit.com/r/minecraftseeds/comments/1s3y7bi/the_closest_we_can_get_to_an_aether_village/) and [Mega Taiga Cove](https://www.reddit.com/r/minecraftseeds/comments/11u0vww/mega_taiga_cove_with_large_floating_islands_seed/). Skyhunt located the sample interiors and measured both under the same Java 26.3 scoring rules as its new candidates. These are controls, not prior volume records.

For the general search method see [hzyhhzy's account of the height-305 search](https://github.com/hzyhhzy/codex-minecraft-seed-methodology/blob/main/examples/highest-natural-terrain/README.md). The targets and algorithms are different. The shared idea is to spend expensive generation time only on a shortlist.

The early pilot used the original branch implementation with the fast erosion screen. Later batches use the gradient table and the wide screen. The first pilot's wall time was not recorded. Worker seconds sum the scout's per-seed elapsed times across concurrent workers. Experiment scripts record their own measurements locally and overwrite the corresponding benchmark JSON when rerun.
