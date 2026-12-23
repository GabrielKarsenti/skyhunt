import com.mojang.serialization.Lifecycle;
import java.nio.file.Path;
import java.util.*;
import net.minecraft.SharedConstants;
import net.minecraft.commands.Commands;
import net.minecraft.core.MappedRegistry;
import net.minecraft.core.registries.Registries;
import net.minecraft.gametest.framework.GameTestServer;
import net.minecraft.server.*;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.notifications.EmptyNotificationService;
import net.minecraft.server.packs.repository.*;
import net.minecraft.server.permissions.LevelBasedPermissionSet;
import net.minecraft.server.players.PlayerList;
import net.minecraft.util.Util;
import net.minecraft.world.level.*;
import net.minecraft.world.level.dimension.LevelStem;
import net.minecraft.world.level.levelgen.*;
import net.minecraft.world.level.levelgen.presets.WorldPresets;
import net.minecraft.world.level.storage.*;

// Run only in an isolated scratch directory. No sockets, ticks, client session or existing saves.
final class Vanilla implements AutoCloseable {
    private final GameTestServer server;
    final ServerLevel level;

    Vanilla(long seed) throws Exception {
        SharedConstants.tryDetectVersion();
        Bootstrap.bootStrap();
        var storage =
            LevelStorageSource.createDefault(Path.of("scratch")).validateAndCreateAccess("sample");
        var packs = ServerPacksSource.createVanillaTrustedRepository();
        packs.reload();
        var config = WorldDataConfiguration.DEFAULT;
        var settings = new LevelSettings(
            "Sample", GameType.CREATIVE, LevelSettings.DifficultySettings.DEFAULT, true, config);
        var init =
            new WorldLoader.InitConfig(new WorldLoader.PackConfig(packs, config, false, true),
                Commands.CommandSelection.DEDICATED, LevelBasedPermissionSet.OWNER);
        WorldStem stem =
            Util.<WorldStem>blockUntilDone(ex -> WorldLoader.load(init, ctx -> {
                    var dimensions = ctx.datapackWorldRegistries()
                                         .lookupOrThrow(Registries.WORLD_PRESET)
                                         .getOrThrow(WorldPresets.NORMAL)
                                         .value()
                                         .createWorldDimensions();
                    var baked = dimensions.bake(
                        new MappedRegistry<LevelStem>(Registries.LEVEL_STEM, Lifecycle.stable())
                            .freeze());
                    var data = new PrimaryLevelData(
                        settings, baked.specialWorldProperty(), baked.lifecycle());
                    data.setInitialized(true); // Skip spawn preparation. We never measure spawn.
                    var gen = new WorldGenSettings(new WorldOptions(seed, true, false), dimensions);
                    return new WorldLoader.DataLoadOutput<>(
                        new LevelDataAndDimensions.WorldDataAndGenSettings(data, gen),
                        baked.dimensionsRegistryAccess());
                }, WorldStem::new, Util.backgroundExecutor(), ex)).get();
        var ctor = GameTestServer.class.getDeclaredConstructor(Thread.class,
            LevelStorageSource.LevelStorageAccess.class, PackRepository.class, WorldStem.class,
            Optional.class, boolean.class, int.class);
        ctor.setAccessible(true);
        server = ctor.newInstance(
            Thread.currentThread(), storage, packs, stem, Optional.empty(), false, 1);
        server.setPlayerList(new PlayerList(server, server.registries(),
            storage.createPlayerStorage(), new EmptyNotificationService()) {});
        var create = MinecraftServer.class.getDeclaredMethod("createLevels");
        create.setAccessible(true);
        create.invoke(server);
        level = server.overworld();
        if (level.getSeed() != seed
            || !(level.getChunkSource().getGenerator() instanceof NoiseBasedChunkGenerator))
            throw new IllegalStateException("Unexpected generator");
    }

    @Override
    public void close() {
        server.close();
    }
}
