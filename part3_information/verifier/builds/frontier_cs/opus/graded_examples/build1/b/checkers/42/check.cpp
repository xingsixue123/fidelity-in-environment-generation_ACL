// Checker for problem 42 (packing n unit squares, rotations allowed, into the
// smallest axis-parallel square container).
// Usage: check <input> <contestant output> <reference file>
// Reference file: one real s(n) = stored comparison side length.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <map>
#include <unordered_map>
#include <utility>
#include <vector>

#include "chk.h"
using namespace chk;

static const double kEps = 1e-7;

// Fallback only (reference files are shipped): s(n) for the n <= 100 values
// reached by the test set, s(n) = 2 s(ceil(n/4)) above 100.
static double fallbackS(long long n) {
    const double r2 = std::sqrt(2.0), r7 = std::sqrt(7.0);
    static const std::map<long long, double> t = {
        {5, 2.7072},           {10, 3 + 1 / r2},       {17, 4.6756},       {19, 3 + 4 * r2 / 3},
        {26, 3.5 + 1.5 * r2},  {28, 3 + 2 * r2},       {29, 5.9344},       {44, 7.0},
        {55, 7.9871},          {66, 3 + 4 * r2},       {67, 8 + 1 / r2},   {68, 7.5 + r7 / 2},
        {74, 9.0},             {85, 5.5 + 3 * r2},     {89, 5 + 3.5 * r2}};
    if (n > 100) return 2.0 * fallbackS((n + 3) / 4);
    auto it = t.find(n);
    if (it != t.end()) return it->second;
    return std::ceil(std::sqrt(static_cast<double>(n)));  // unknown n: integer grid side
}

struct Sq {
    double x, y, c, s;  // centre, cos/sin of the rotation angle
};

// Signed separation of two unit squares (max over the 4 SAT axes of the gap
// between projections).  Negative value = penetration depth.
static double separation(const Sq& a, const Sq& b) {
    double best = -1e300;
    const double axes[4][2] = {{a.c, a.s}, {-a.s, a.c}, {b.c, b.s}, {-b.s, b.c}};
    for (const auto& ax : axes) {
        double nx = ax[0], ny = ax[1];
        double ha = 0.5 * (std::fabs(nx * a.c + ny * a.s) + std::fabs(-nx * a.s + ny * a.c));
        double hb = 0.5 * (std::fabs(nx * b.c + ny * b.s) + std::fabs(-nx * b.s + ny * b.c));
        double d = std::fabs((a.x - b.x) * nx + (a.y - b.y) * ny) - ha - hb;
        best = std::max(best, d);
    }
    return best;
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <in> <out> [ref]");
    Reader in(argv[1]);
    long long n = needInt(in, 1, 10000000, "n (input)");

    double sref = -1;
    if (argc >= 4) {
        Reader rf(argv[3]);
        std::string t;
        double v;
        if (rf.ok() && rf.next(t) && parseReal(t, v) && v > 0) sref = v;
    }
    if (sref <= 0) sref = fallbackS(n);

    Reader out(argv[2]);
    if (!out.ok()) reject("cannot open output");
    double L = needReal(out, "L");
    std::vector<Sq> q(static_cast<size_t>(n));
    const double deg = std::acos(-1.0) / 180.0;
    for (long long i = 0; i < n; ++i) {
        double x = needReal(out, "x_i");
        double y = needReal(out, "y_i");
        double a = needReal(out, "a_i");
        if (!(a >= 0.0 && a < 180.0)) {
            char b[128];
            std::snprintf(b, sizeof b, "angle %.10g of square %lld not in [0,180)", a, i + 1);
            reject(b);
        }
        q[i] = {x, y, std::cos(a * deg), std::sin(a * deg)};
    }
    needEof(out);

    // Containment: extent of a rotated unit square around its centre.
    for (long long i = 0; i < n; ++i) {
        const Sq& s = q[i];
        double h = 0.5 * (std::fabs(s.c) + std::fabs(s.s));
        double viol = std::max({-(s.x - h), (s.x + h) - L, -(s.y - h), (s.y + h) - L});
        if (!(viol <= kEps)) {
            char b[160];
            std::snprintf(b, sizeof b, "square %lld sticks out of the container by %.3g", i + 1, viol);
            reject(b);
        }
    }

    // Non-overlap: only centres closer than sqrt(2) can interact.  Bucket the
    // centres in cells of side 1.5 and test neighbouring cells.  A cell can hold
    // at most 8 pairwise interior-disjoint unit squares (area argument), so a
    // crowded cell is rejected right away and the work stays linear.
    const double cell = 1.5;
    // Any valid packing with L > 1e12 scores below 1e-7 points; such outputs get
    // 0 so that the cell indices below always fit comfortably in 64 bits.
    if (!(L <= 1e12)) reject("container side above 1e12 (worth < 1e-7 points); not scored");
    struct KeyHash {
        size_t operator()(const std::pair<long long, long long>& k) const {
            uint64_t h = static_cast<uint64_t>(k.first) * 0x9E3779B97F4A7C15ULL;
            h ^= static_cast<uint64_t>(k.second) + 0x632BE59BD9B4E019ULL + (h << 6) + (h >> 2);
            return static_cast<size_t>(h);
        }
    };
    std::unordered_map<std::pair<long long, long long>, std::vector<int>, KeyHash> grid;
    grid.reserve(static_cast<size_t>(n) * 2);
    auto key = [](long long cx, long long cy) { return std::make_pair(cx, cy); };
    std::vector<long long> cxs(static_cast<size_t>(n)), cys(static_cast<size_t>(n));
    for (long long i = 0; i < n; ++i) {
        long long cx = static_cast<long long>(std::floor(q[i].x / cell));
        long long cy = static_cast<long long>(std::floor(q[i].y / cell));
        cxs[i] = cx;
        cys[i] = cy;
        auto& v = grid[key(cx, cy)];
        v.push_back(static_cast<int>(i));
        if (v.size() > 12) reject("too many squares in a 1.5x1.5 cell: interiors must overlap");
    }
    for (long long i = 0; i < n; ++i) {
        for (long long dx = -1; dx <= 1; ++dx)
            for (long long dy = -1; dy <= 1; ++dy) {
                auto it = grid.find(key(cxs[i] + dx, cys[i] + dy));
                if (it == grid.end()) continue;
                for (int j : it->second) {
                    if (j <= i) continue;
                    double sep = separation(q[i], q[j]);
                    if (sep < -kEps) {
                        char b[160];
                        std::snprintf(b, sizeof b, "squares %lld and %d overlap (depth %.3g)", i + 1,
                                      j + 1, -sep);
                        reject(b);
                    }
                }
            }
    }

    char msg[160];
    std::snprintf(msg, sizeof msg, "valid: L=%.12f, s(n)=%.12f", L, sref);
    long long r = static_cast<long long>(std::llround(std::sqrt(static_cast<double>(n))));
    if (r * r == n) finish(L <= std::sqrt(static_cast<double>(n)) + 1e-12 ? 100.0 : 0.0, msg);
    if (L == 0) finish(100, msg);
    if (!(L > 0)) reject("non-positive container side");
    double low = 60.0 * sref / L;
    finish(bandScore(low, sref / L), msg);
}
