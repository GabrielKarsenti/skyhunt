import java.util.Arrays;

public final class GeometryTest {
    static Measure.Result measure(Measure.World w) {
        return new Measure(w, 4L, -5, 110, 7).run();
    }
    static void expect(boolean b, String msg) {
        if (!b)
            throw new AssertionError(msg);
    }
    public static void main(String[] args) {
        Measure.World cube = (x, y,
            z) -> (x >= -6 && x <= -4 && z >= 6 && z <= 8 && y >= 109 && y <= 111) ? "stone" : null;
        var r = measure(cube);
        expect(r.coreBlocks == 27 && r.columns == 9 && r.medianGap == 45 && r.maxGap == 45,
            "3x3x3 cube");
        expect(Arrays.equals(r.min, new int[] {-6, 109, 6}) && r.strictStatus.equals("isolated"),
            "negative positions");
        expect(measure((x, y, z) -> null).status.equals("empty_anchor"), "no block");
        var column = measure((x, y, z) -> x == -5 && z == 7 && y <= 110 ? "stone" : null);
        expect(column.status.equals("reaches_y63"), "a single block connection");
        var diagonal =
            measure((x, y, z) -> x == -3 && z == 9 && y <= 108 ? "stone" : cube.read(x, y, z));
        expect(diagonal.coreBlocks == 27 && diagonal.diagonalContacts == 1
                && diagonal.strictStatus.equals("reaches_y63"),
            "corner bridge");
        var tree =
            measure((x, y, z) -> x == -5 && z == 7 && y < 109 ? "oak_log" : cube.read(x, y, z));
        expect(tree.status.equals("reaches_y63"), "wood must not conceal a connection");
        var linked =
            measure((x, y, z)
                        -> y == 110 && z == 7 && x >= -5 && x <= 0 ? (x == -3 ? "oak_log" : "stone")
                                                                   : null);
        expect(linked.terrainBlocks == 5 && linked.coreBlocks == 3 && linked.connectedBlocks == 6,
            "decoration bridge");
        var clipped = measure((x, y, z) -> y == 110 && z == 7 ? "stone" : null);
        expect(clipped.status.equals("window_limit"), "never accept clipped components");
        expect(measure((x, y, z) -> x == -5 && y == 110 && z == 7 ? "short_grass" : null)
                   .status.equals("no_terrain"),
            "vegetation");
        System.out.println("9 geometry checks passed");
    }
}
