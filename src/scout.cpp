// Skyhunt: heuristic search only. Signed world seeds are printed as decimal strings.
#include <algorithm>
#include <charconv>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <vector>

#include "terrainnoise.h"

using namespace std;
struct Point {
    int x, y, z;
};
struct Hit {
    Point anchor, lo, hi;
    int cells;
    float factor;
};
struct Col {
    float factor, offset;
    double jagged;
    uint32_t seen = 0, solid = 0, used = 0, visiting = 0;
};
struct Search {
    TerrainNoise tn{};
    const bool reference = std::getenv("SKY_REFERENCE") != nullptr;
    const bool interior = std::getenv("SKY_INTERIOR") != nullptr;
    const bool wide = std::getenv("SKY_WIDE") != nullptr;
    // Quick approximation of the first two octaves in each erosion sampler.
    // Installed generators use decreasing weights. Remaining octaves are fine detail.
    double lowErosion(int x, int z) {
        auto &dp = tn.g.bn.climate[NP_EROSION];
        double total = 0;
        for (int i = 0; i < 2; i++) {
            auto &oct = i ? dp.octB : dp.octA;
            double scale = i ? 337. / 331. : 1.;
            for (int j = 0; j < 2; j++) {
                auto &o = oct.octaves[j];
                double mul = o.lacunarity * scale;
                total += o.amplitude * samplePerlin(&o, x * mul, 0, z * mul, 0, 0);
            }
        }
        return total * dp.amplitude;
    }
    unordered_map<uint64_t, Col> memo;
    vector<Hit> hits;
    long probes = 0, passed = 0, samples = 0, roots = 0;
    explicit Search(int64_t seed) {
        if (!setupTerrainNoise(&tn, MC_26_3, 0) || !initTerrainNoise(&tn, seed, DIM_OVERWORLD))
            throw runtime_error("Cannot initialize terrain");
    }
    static uint64_t key(int x, int z) { return (uint64_t(uint32_t(x)) << 32) | uint32_t(z); }
    Col column(int x, int z, float *p) {
        float k = getSpline(tn.jaggednessSpline, p);
        double j =
            k == 0 ? 0 : sampleDoublePerlin(&tn.noises[OTP_JAGGED], x * 1500.0, 0, z * 1500.0);
        return {getSpline(tn.factorSpline, p), getSpline(tn.g.bn.sp, p) - 0.50375f,
                k * (j < 0 ? j * 0.5 : j)};
    }
    Col &at(int x, int z) {
        auto [it, inserted] = memo.try_emplace(key(x, z));
        if (inserted) {
            float p[4];
            sampleNoiseParameters(&tn.g.bn, x / 4, z / 4, p);
            it->second = column(x, z, p);
        }
        return it->second;
    }
    bool rock(Col &c, int x, int y, int z) {
        uint32_t b = 1u << (y / 8);
        if (!(c.seen & b)) {
            c.seen |= b;
            samples++;
            if (sampleSlopedCheese(&tn, x, y, z, c.offset, c.factor, c.jagged) >
                (y == 248 ? 0.078125 : 0.0))
                c.solid |= b;
        }
        return (c.solid & b) != 0;
    }
    // If a path reaches the base plane or a previously tested component, abandon it.
    // Reject oversized or cropped regions. Finalist measurement always happens in Java.
    void trace(Point a, float factor) {
        constexpr Point dirs[] = {{0, -8, 0}, {4, 0, 0},  {-4, 0, 0},
                                  {0, 0, 4},  {0, 0, -4}, {0, 8, 0}};
        vector<Point> stack{a}, cells;
        Point lo = a, hi = a;
        int n = 0;
        roots++;
        vector<pair<Col *, uint32_t>> pending;
        struct Finish {
            decltype(pending) &marks;
            ~Finish() {
                for (auto [c, b] : marks) {
                    c->used |= b;
                    c->visiting &= ~b;
                }
            }
        } finish{pending};
        // Mark visited nodes as part of this traversal, disjoint from earlier traces.
        while (!stack.empty()) {
            auto p = stack.back();
            stack.pop_back();
            if (p.y >= 256) continue;
            auto &c = at(p.x, p.z);
            auto bit = 1u << (p.y / 8);
            if (!rock(c, p.x, p.y, p.z)) continue;
            if (c.used & bit) return;
            if (c.visiting & bit) continue;
            c.visiting |= bit;
            pending.push_back({&c, bit});
            if (p.y <= 64 || ++n > 24000 || abs(p.x - a.x) > 256 || abs(p.z - a.z) > 256) return;
            if (interior) cells.push_back(p);
            lo = {min(lo.x, p.x), min(lo.y, p.y), min(lo.z, p.z)};
            hi = {max(hi.x, p.x), max(hi.y, p.y), max(hi.z, p.z)};
            for (auto d : dirs) stack.push_back({p.x + d.x, p.y + d.y, p.z + d.z});
        }
        // Only on a retry: choose the sampled cell with the widest solid
        // neighborhood. This avoids testing the same eroded edge twice.
        if (interior && n >= 4) {
            int best = -1;
            for (auto p : cells) {
                int clearance = 0;
                for (auto d : dirs) {
                    for (int j = 1; j <= 6; j++) {
                        int y = p.y + d.y * j;
                        auto it = memo.find(key(p.x + d.x * j, p.z + d.z * j));
                        if (y < 64 || y >= 256 || it == memo.end() ||
                            !(it->second.visiting & (1u << (y / 8))))
                            break;
                        clearance += 7 - j;
                    }
                }
                if (clearance > best) {
                    best = clearance;
                    a = p;
                }
            }
        }
        if (n >= 4) hits.push_back({a, lo, hi, n, factor});
    }
    void probe(int x, int z, float limit) {
        probes++;
        // Fast screen. In the low-factor spline branch, erosion must be high.
        // Unshifted climate is an estimate; measure misses against the reference mode.
        if (limit <= 1.0f && !reference) {
            auto *e = &tn.g.bn.climate[NP_EROSION];
            if (wide) {
                double approx = lowErosion(x / 4, z / 4);
                if (approx < 0.25 || approx > 0.76) return;
                double real = sampleDoublePerlin(e, x / 4, 0, z / 4);
                if (real < 0.39 || real > 0.61) return;
                double c =
                    sampleDoublePerlin(&tn.g.bn.climate[NP_CONTINENTALNESS], x / 4, 0, z / 4);
                if (c < -0.225 || c > 0.12) return;
            } else if (sampleDoublePerlin(e, x / 4, 0, z / 4) < 0.32)
                return;
        }
        float p[4];
        sampleNoiseParameters(&tn.g.bn, x / 4, z / 4, p);
        if (getSpline(tn.factorSpline, p) > limit) return;
        passed++;
        Col c = column(x, z, p);
        bool air = false;
        for (int y = 80; y <= 240; y += 16) {
            if (!rock(c, x, y, z)) {
                air = true;
                continue;
            }
            if (!air) continue;
            auto &cc = memo.try_emplace(key(x, z), c).first->second;
            if (!(cc.used & (1u << (y / 8)))) trace({x, y, z}, cc.factor);
            air = false;
        }
    }
};
template <class T>
T number(const char *arg) {
    string s(arg);
    T v{};
    auto [p, ec] = from_chars(s.data(), s.data() + s.size(), v);
    if (ec != errc{} || p != s.data() + s.size()) throw invalid_argument(s);
    return v;
}
int main(int argc, char **argv) try {
    if (argc != 8)
        throw invalid_argument("scout FIRST_SEED COUNT CENTER_X CENTER_Z RADIUS STEP FACTOR_X100");
    int64_t first = number<int64_t>(argv[1]);
    int count = number<int>(argv[2]), cx = number<int>(argv[3]), cz = number<int>(argv[4]),
        radius = number<int>(argv[5]), step = number<int>(argv[6]), factor = number<int>(argv[7]);
    if (count < 1 || count > 1000000 || first > INT64_MAX - count + 1 || step < 4 || step % 4 ||
        radius < 0 || radius > 65536 || radius / step > 512 ||
        abs(int64_t(cx)) + radius > 29999000 || abs(int64_t(cz)) + radius > 29999000 ||
        factor < 63 || factor > 1000)
        throw invalid_argument("Invalid bounds or step");
    for (int i = 0; i < count; i++) {
        auto start = chrono::steady_clock::now();
        auto s = make_unique<Search>(first + i);
        int r = radius / step * step;
        for (int x = (cx & ~3) - r; x <= (cx & ~3) + r; x += step)
            for (int z = (cz & ~3) - r; z <= (cz & ~3) + r; z += step)
                s->probe(x, z, factor / 100.f);
        sort(s->hits.begin(), s->hits.end(),
             [](const Hit &a, const Hit &b) { return a.cells > b.cells; });
        for (auto &h : s->hits)
            cout << first + i << ',' << h.cells * 128 << ',' << h.anchor.x << ',' << h.anchor.y
                 << ',' << h.anchor.z << ',' << h.lo.x << ',' << h.lo.y << ',' << h.lo.z << ','
                 << h.hi.x << ',' << h.hi.y << ',' << h.hi.z << ',' << h.factor << '\n';
        cout.flush();
        cerr << first + i << ',' << s->probes << ',' << s->passed << ',' << s->samples << ','
             << s->roots << ',' << s->hits.size() << ','
             << chrono::duration<double>(chrono::steady_clock::now() - start).count() << '\n';
    }
    return 0;
} catch (const exception &e) {
    cerr << "Error: " << e.what() << '\n';
    return 1;
}
