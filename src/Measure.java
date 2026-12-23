import com.google.gson.GsonBuilder;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.zip.GZIPOutputStream;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.world.level.chunk.LevelChunk;
import net.minecraft.world.level.chunk.status.ChunkStatus;

// All non-air blocks except plain water and lava can form connections.
// Volume counts only the explicit terrain whitelist. No leaves, logs or building blocks.
public final class Measure {
    static final Set<String> NATURAL = Set.of((
        "stone granite diorite andesite deepslate tuff calcite dripstone_block "
        + "dirt grass_block coarse_dirt rooted_dirt podzol mycelium "
        + "sand red_sand gravel sandstone red_sandstone clay mud moss_block pale_moss_block "
        + "snow_block ice packed_ice blue_ice powder_snow terracotta white_terracotta "
          + "orange_terracotta "
        + "yellow_terracotta brown_terracotta red_terracotta light_gray_terracotta "
        + "coal_ore copper_ore iron_ore emerald_ore gold_ore diamond_ore redstone_ore lapis_ore "
        + "infested_stone")
            .split(" "));
    static final int W = 512, H = 256, FLOOR = 63, MAX_BLOCKS = 2_000_000;
    static final int[] DELTA = {-W * W, -W, W, -1, 1, W * W};
    static boolean terrain(String id) {
        return NATURAL.contains(id);
    }

    interface World {
        String read(int x, int y, int z);
    }
    static final class Chunks implements World {
        private final Vanilla game;
        private final BlockPos.MutableBlockPos pos = new BlockPos.MutableBlockPos();
        private final Map<Long, LevelChunk> chunks = new HashMap<>();
        private final Map<Object, String> names = new IdentityHashMap<>();
        Chunks(Vanilla game) {
            this.game = game;
        }
        public String read(int x, int y, int z) {
            long key = ((long) (x >> 4) << 32) | ((z >> 4) & 0xffffffffL);
            LevelChunk c = chunks.get(key);
            if (c == null) {
                if (chunks.size() >= 512)
                    throw new Limit("chunk_limit");
                c = game.level.getChunk(x >> 4, z >> 4);
                if (c.getPersistedStatus() != ChunkStatus.FULL)
                    throw new IllegalStateException("Incomplete chunk");
                chunks.put(key, c);
            }
            var state = c.getBlockState(pos.set(x, y, z));
            if (state.isAir())
                return null;
            var id = names.computeIfAbsent(
                state.getBlock(), b -> BuiltInRegistries.BLOCK.getKey(state.getBlock()).getPath());
            return id.equals("water") || id.equals("lava") ? null : id;
        }
    }
    static final class Limit extends RuntimeException {
        Limit(String reason) {
            super(reason);
        }
    }
    static class Result {
        String seed, status, version = "26.3", preset = "normal", biome;
        int[] anchor, min, max;
        int terrainBlocks, connectedBlocks, columns, chunks, diagonalContacts;
        String view, strictStatus;
        int coreBlocks, medianGap, maxGap;
        Map<String, Integer> counts = new TreeMap<>();
    }
    private final int ox, oz;
    private final World world;
    private final BitSet seen = new BitSet(W * W * H), inside = new BitSet(W * W * H);
    private final int[] queue = new int[MAX_BLOCKS];
    private int size;
    private final Result result = new Result();
    Measure(World world, long seed, int x, int y, int z) {
        this.world = world;
        result.seed = Long.toString(seed);
        result.anchor = new int[] {x, y, z};
        ox = x - W / 2;
        oz = z - W / 2;
    }
    int x(int p) {
        return ox + p % W;
    }
    int z(int p) {
        return oz + (p / W) % W;
    }
    int y(int p) {
        return FLOOR + p / (W * W);
    }
    void visit(int p) {
        if (seen.get(p))
            return;
        seen.set(p);
        int x = x(p), y = y(p), z = z(p);
        String id = world.read(x, y, z);
        if (id == null)
            return;
        if (y == FLOOR)
            throw new Limit("reaches_y63");
        if (y == FLOOR + H - 1 || x == ox || z == oz || x == ox + W - 1 || z == oz + W - 1)
            throw new Limit("window_limit");
        if (size >= MAX_BLOCKS)
            throw new Limit("block_limit");
        inside.set(p);
        queue[size++] = p;
    }
    // A tree or a village road could connect two pieces. Rank only the largest
    // face-connected terrain component, even when their shared shell is detached.
    int largestCore(BitSet natural) {
        int largest = 0;
        int[] work = new int[size];
        for (int start = natural.nextSetBit(0); start >= 0; start = natural.nextSetBit(start + 1)) {
            int n = 1;
            work[0] = start;
            natural.clear(start);
            for (int i = 0; i < n; i++)
                for (int d : DELTA) {
                    int p = work[i] + d;
                    if (natural.get(p)) {
                        natural.clear(p);
                        work[n++] = p;
                    }
                }
            largest = Math.max(largest, n);
        }
        return largest;
    }

    // Flood separately through edges and corners. Count none of the satellites
    // towards the face-connected score. Seen face neighbours are already empty.
    String strict(BitSet touching) {
        if (touching.isEmpty())
            return "isolated";
        int[] work = new int[MAX_BLOCKS];
        BitSet done = (BitSet) seen.clone();
        int n = 0;
        for (int p = touching.nextSetBit(0); p >= 0; p = touching.nextSetBit(p + 1)) {
            if (n == MAX_BLOCKS)
                return "block_limit";
            work[n++] = p;
            done.set(p);
        }
        try {
            for (int i = 0; i < n; i++) {
                int p = work[i];
                if (y(p) <= FLOOR)
                    return "reaches_y63";
                if (y(p) >= FLOOR + H - 1 || x(p) == ox || x(p) == ox + W - 1 || z(p) == oz
                    || z(p) == oz + W - 1)
                    return "window_limit";
                for (int dy = -1; dy <= 1; dy++)
                    for (int dz = -1; dz <= 1; dz++)
                        for (int dx = -1; dx <= 1; dx++) {
                            int q = p + dy * W * W + dz * W + dx;
                            if (done.get(q))
                                continue;
                            done.set(q);
                            if (world.read(x(q), y(q), z(q)) != null) {
                                if (n == MAX_BLOCKS)
                                    return "block_limit";
                                work[n++] = q;
                            }
                        }
            }
        } catch (Limit stop) {
            return stop.getMessage();
        }
        return "isolated";
    }

    Result run() {
        int startY = result.anchor[1];
        if (startY <= FLOOR || startY >= FLOOR + H - 1)
            throw new IllegalArgumentException("Anchor Y must be 64 to 317");
        try {
            visit((startY - FLOOR) * W * W + W / 2 * W + W / 2);
            if (size == 0)
                throw new Limit("empty_anchor");
            for (int i = 0; i < size; i++)
                for (int d : DELTA) visit(queue[i] + d);
            int[] lo = {Integer.MAX_VALUE, Integer.MAX_VALUE, Integer.MAX_VALUE};
            int[] hi = {Integer.MIN_VALUE, Integer.MIN_VALUE, Integer.MIN_VALUE};
            BitSet footprint = new BitSet(W * W);
            BitSet diagonal = new BitSet(W * W * H), touching = new BitSet(W * W * H),
                   natural = new BitSet(W * W * H);
            int[] bottom = new int[W * W];
            Arrays.fill(bottom, Integer.MAX_VALUE);
            for (int i = 0; i < size; i++) {
                int p = queue[i];
                int x = x(p), y = y(p), z = z(p);
                String id = world.read(x, y, z);
                result.counts.merge(id, 1, Integer::sum);
                if (terrain(id)) {
                    result.terrainBlocks++;
                    natural.set(p);
                }
                bottom[p % (W * W)] = Math.min(bottom[p % (W * W)], p);
                footprint.set(p % (W * W));
                lo[0] = Math.min(lo[0], x);
                lo[1] = Math.min(lo[1], y);
                lo[2] = Math.min(lo[2], z);
                hi[0] = Math.max(hi[0], x);
                hi[1] = Math.max(hi[1], y);
                hi[2] = Math.max(hi[2], z);
                for (int dy = -1; dy <= 1; dy++)
                    for (int dz = -1; dz <= 1; dz++)
                        for (int dx = -1; dx <= 1; dx++) {
                            int n = p + dy * W * W + dz * W + dx;
                            if (!seen.get(n) && !diagonal.get(n)) {
                                diagonal.set(n);
                                if (world.read(x + dx, y + dy, z + dz) != null) {
                                    result.diagonalContacts++;
                                    touching.set(n);
                                }
                            }
                        }
            }
            result.coreBlocks = largestCore(natural);
            int[] gaps = new int[footprint.cardinality()];
            int cursor = 0;
            for (int col = footprint.nextSetBit(0); col >= 0; col = footprint.nextSetBit(col + 1)) {
                int p = bottom[col], base = y(p) - 1;
                while (base > FLOOR && world.read(x(p), base, z(p)) == null) base--;
                gaps[cursor++] = y(p) - base - 1;
            }
            Arrays.sort(gaps);
            result.medianGap = gaps[gaps.length / 2];
            result.maxGap = gaps[gaps.length - 1];
            result.strictStatus = strict(touching);
            result.min = lo;
            result.max = hi;
            result.columns = footprint.cardinality();
            result.connectedBlocks = size;
            result.status = result.terrainBlocks == 0 ? "no_terrain" : "detached";
            int dist = Math.max(55, Math.max(hi[0] - lo[0], hi[1] - lo[1]) + 30);
            result.view = "/tp @s " + Math.floorDiv(lo[0] + hi[0], 2) + " " + (hi[1] + 12) + " "
                + (lo[2] - dist) + " 0 18";
        } catch (Limit stop) {
            result.status = stop.getMessage();
            result.counts.clear();
            result.terrainBlocks = 0;
        }
        return result;
    }
    // Full, sorted list is independent of traversal order and can be re-counted offline.
    void dump(Path path) throws IOException {
        try (var out = new BufferedWriter(new OutputStreamWriter(
                 new GZIPOutputStream(Files.newOutputStream(path)), StandardCharsets.UTF_8))) {
            out.write("x\ty\tz\tblock\n");
            for (int p = inside.nextSetBit(0); p >= 0; p = inside.nextSetBit(p + 1)) {
                out.write(
                    x(p) + "\t" + y(p) + "\t" + z(p) + "\t" + world.read(x(p), y(p), z(p)) + "\n");
            }
        }
    }
    public static void main(String[] args) {
        try {
            long seed = Long.parseLong(args[0]);
            int x = Integer.parseInt(args[1]), y = Integer.parseInt(args[2]),
                z = Integer.parseInt(args[3]);
            if (Math.abs((long) x) > 29999000 || Math.abs((long) z) > 29999000)
                throw new IllegalArgumentException("Outside scan area");
            Path dir = Path.of(args[4]);
            String json;
            try (var game = new Vanilla(seed)) {
                var chunks = new Chunks(game);
                if (args.length == 9) {
                    // Reverse pre-generation order for a fresh-world repeatability check.
                    int x0 = Integer.parseInt(args[5]), z0 = Integer.parseInt(args[6]);
                    int x1 = Integer.parseInt(args[7]), z1 = Integer.parseInt(args[8]);
                    for (int i = (x1 + 1) >> 4; i >= ((x0 - 1) >> 4); i--)
                        for (int j = (z1 + 1) >> 4; j >= ((z0 - 1) >> 4); j--)
                            chunks.read(i * 16, 128, j * 16);
                }
                var measure = new Measure(chunks, seed, x, y, z);
                Result r = measure.run();
                r.chunks = chunks.chunks.size();
                if (r.status.equals("detached")) {
                    r.biome = game.level.getBiome(new BlockPos(x, y, z)).getRegisteredName();
                    measure.dump(dir.resolve("blocks.tsv.gz"));
                }
                json = new GsonBuilder().setPrettyPrinting().create().toJson(r);
            }
            Files.writeString(dir.resolve("result.json"), json + "\n");
            System.exit(0);
        } catch (Throwable t) {
            t.printStackTrace();
            System.exit(1);
        }
    }
}
