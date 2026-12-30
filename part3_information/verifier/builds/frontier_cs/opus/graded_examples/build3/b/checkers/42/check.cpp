// Checker for problem 42: packing n unit squares (rotations allowed) into a
// square container of side L.
// usage: check <input> <output> <ref>
// ref file: s(n), the comparison side length stored with the test.
#include "chk.h"
#include <unordered_map>
#include <cstdint>
using namespace chk;

static const double EPS = 1e-7;

struct Sq {
    double x, y, c, s;  // center, cos, sin
};

// Penetration depth via the separating axis theorem over the 4 edge normals.
// Returns the minimal projection overlap (<= 0 means separated / touching).
static double penetration(const Sq& a, const Sq& b) {
    double dx = b.x - a.x, dy = b.y - a.y;
    double best = INFINITY;
    const double ax[4][2] = {{a.c, a.s}, {-a.s, a.c}, {b.c, b.s}, {-b.s, b.c}};
    for (int k = 0; k < 4; k++) {
        double wx = ax[k][0], wy = ax[k][1];
        double ra = 0.5 * (std::fabs(a.c * wx + a.s * wy) + std::fabs(-a.s * wx + a.c * wy));
        double rb = 0.5 * (std::fabs(b.c * wx + b.s * wy) + std::fabs(-b.s * wx + b.c * wy));
        double d = std::fabs(dx * wx + dy * wy);
        double ov = ra + rb - d;
        if (ov < best) best = ov;
    }
    return best;
}

int main(int argc, char** argv) {
    if (argc < 3) reject("usage: check in out [ref]");
    std::vector<std::string> in = readAllTokens(argv[1], 4);
    long long n;
    if (in.empty() || !Reader::parseInt(in[0], n) || n < 1 || n > 10000000) reject("bad input");
    long long sq = (long long)std::llround(std::sqrt((double)n));
    while (sq * sq > n) sq--;
    while ((sq + 1) * (sq + 1) <= n) sq++;
    bool squareN = (sq * sq == n);

    double s = 0;
    if (argc >= 4) {
        std::vector<std::string> rf = readAllTokens(argv[3], 4);
        if (!rf.empty()) Reader::parseDouble(rf[0], s);
    }
    if (!(s > 0)) s = std::ceil(std::sqrt((double)n));  // fallback only

    Reader out;
    if (!out.open(argv[2])) reject("cannot open output");
    double L;
    if (!out.readDouble(L)) reject("cannot read L");
    if (!(L > 0)) reject("L must be positive");

    std::vector<Sq> q((size_t)n);
    const double DEG = std::acos(-1.0) / 180.0;
    for (long long i = 0; i < n; i++) {
        double x, y, a;
        if (!out.readDouble(x) || !out.readDouble(y) || !out.readDouble(a))
            reject("fewer than n squares or malformed number");
        if (!(a >= 0.0 && a < 180.0)) reject("angle outside [0,180)");
        double c = std::cos(a * DEG), sn = std::sin(a * DEG);
        double h = 0.5 * (std::fabs(c) + std::fabs(sn));
        double viol = std::max(std::max(h - x, x + h - L), std::max(h - y, y + h - L));
        if (viol > EPS) {
            char buf[160];
            std::snprintf(buf, sizeof buf, "square %lld not inside the container (violation %.3g)", i + 1, viol);
            reject(buf);
        }
        q[(size_t)i] = {x, y, c, sn};
    }
    if (!out.atEOF()) reject("extra data after n squares");

    // A valid container must have area >= n (up to the tolerance); a huge L
    // only matters for its score, which is negligible beyond 1e12.
    if (L > 1e12) finish(0.0, "L too large (score < 1e-7)");

    // Spatial hashing: cell size G > sqrt(2) (sum of circumradii).
    const double G = 1.5;
    struct CellKey {
        int64_t x, y;
        bool operator==(const CellKey& o) const { return x == o.x && y == o.y; }
    };
    struct CellHash {
        size_t operator()(const CellKey& k) const {
            uint64_t h = (uint64_t)k.x * 0x9E3779B97F4A7C15ULL ^ ((uint64_t)k.y + 0x632BE59BD9B4E019ULL) * 0xC2B2AE3D27D4EB4FULL;
            return (size_t)(h ^ (h >> 29));
        }
    };
    std::unordered_map<CellKey, std::vector<int>, CellHash> cells;
    cells.reserve((size_t)n * 2);
    std::vector<int64_t> CX((size_t)n), CY((size_t)n);
    for (long long i = 0; i < n; i++) {
        int64_t cx = (int64_t)std::floor(q[(size_t)i].x / G);
        int64_t cy = (int64_t)std::floor(q[(size_t)i].y / G);
        CX[(size_t)i] = cx;
        CY[(size_t)i] = cy;
        auto& v = cells[CellKey{cx, cy}];
        v.push_back((int)i);
        // Squares with centers in one cell lie in a (G+sqrt2)^2 ~ 8.5 area region:
        // more than 12 of them must overlap.
        if (v.size() > 12) reject("squares overlap (too many centers in a small region)");
    }
    for (long long i = 0; i < n; i++) {
        for (int ddx = -1; ddx <= 1; ddx++)
            for (int ddy = -1; ddy <= 1; ddy++) {
                auto it = cells.find(CellKey{CX[(size_t)i] + ddx, CY[(size_t)i] + ddy});
                if (it == cells.end()) continue;
                for (int j : it->second) {
                    if (j <= i) continue;
                    double pen = penetration(q[(size_t)i], q[(size_t)j]);
                    if (pen > EPS) {
                        char buf[160];
                        std::snprintf(buf, sizeof buf, "squares %lld and %d overlap (depth %.3g)", i + 1, j + 1, pen);
                        reject(buf);
                    }
                }
            }
    }

    double pts;
    if (squareN) {
        pts = (L <= std::sqrt((double)n) + 1e-12) ? 100.0 : 0.0;
    } else {
        double Lx = 60.0 * s / L;
        pts = (Lx <= 60.0) ? Lx : upperMin(L, s);
    }
    char buf[160];
    std::snprintf(buf, sizeof buf, "valid: L=%.12g s(n)=%.12g", L, s);
    finish(pts, buf);
}
