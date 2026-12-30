// Checker for problem 42: pack n unit squares (arbitrary rotation) into a square of side L (minimize L).
#include <algorithm>
#include <exception>

#include "common.h"

using namespace chk;

static const double EPS = 1e-7;

// Recorded comparison side lengths s(m) for the non-square base cases (supplied by the owner).
static bool base_s(long long m, double& s) {
    static const std::pair<long long, double> T[] = {
        {5, 2.7072},
        {10, 3.7071067811865475},
        {17, 4.6756},
        {19, 4.885618083164127},
        {26, 5.621320343559643},
        {28, 5.82842712474619},
        {29, 5.9344},
        {44, 7.0},
        {55, 7.9871},
        {66, 8.65685424949238},
        {67, 8.707106781186548},
        {68, 8.822875655532295},
        {74, 9.0},
        {85, 9.742640687119286},
        {89, 9.949747468305834},
    };
    for (auto& e : T)
        if (e.first == m) {
            s = e.second;
            return true;
        }
    return false;
}

static long long isqrt_ll(long long v) {
    long long r = static_cast<long long>(std::sqrt(static_cast<double>(v)));
    while (r > 0 && r * r > v) --r;
    while ((r + 1) * (r + 1) <= v) ++r;
    return r;
}

// s(n): recorded value for n <= 100, otherwise s(n) = 2 * s(ceil(n/4)) applied repeatedly.
// Returns false if the chain does not end in a recorded value (never happens on the official tests).
static bool comparison_side(long long n, double& s) {
    double mult = 1.0;
    while (n > 100) {
        n = (n + 3) / 4;
        mult *= 2.0;
    }
    double b;
    if (!base_s(n, b)) return false;
    s = mult * b;
    return true;
}

struct Sq {
    double x, y;   // center
    double c, s;   // cos, sin of rotation
    double h;      // half extent of the axis-aligned bounding box = 0.5(|c|+|s|)
};

// Separating-axis test on the four edge normals. Returns true if the pair is accepted, i.e. on at
// least one axis the projected intervals overlap by at most EPS.
static bool pair_ok(const Sq& A, const Sq& B) {
    const double dx = B.x - A.x, dy = B.y - A.y;
    const double ax[4][2] = {{A.c, A.s}, {-A.s, A.c}, {B.c, B.s}, {-B.s, B.c}};
    for (int t = 0; t < 4; ++t) {
        const double ux = ax[t][0], uy = ax[t][1];
        // half-length of each square's projection onto u
        const double ha = 0.5 * (std::fabs(ux * A.c + uy * A.s) + std::fabs(-ux * A.s + uy * A.c));
        const double hb = 0.5 * (std::fabs(ux * B.c + uy * B.s) + std::fabs(-ux * B.s + uy * B.c));
        const double d = ux * dx + uy * dy;  // projected center of B relative to A
        // intervals [-ha, ha] and [d-hb, d+hb]
        const double overlap = std::min(ha, d + hb) - std::max(-ha, d - hb);
        if (overlap <= EPS) return true;
    }
    return false;
}

static void run(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <input> <output> [reference]");
    std::vector<long long> in;
    if (!read_input_ints(argv[1], in) || in.empty()) finish(0, "cannot read input");
    const long long n = in[0];
    if (n < 1 || n > 100000) finish(0, "input out of range");

    Output out(argv[2]);
    if (!out.ok()) reject("cannot open output");
    const double L = out.next_real("L");
    std::vector<Sq> sq(static_cast<size_t>(n));
    const double DEG = std::acos(-1.0) / 180.0;
    for (long long i = 0; i < n; ++i) {
        Sq& q = sq[static_cast<size_t>(i)];
        q.x = out.next_real("x");
        q.y = out.next_real("y");
        const double a = out.next_real("angle");
        if (!(a >= 0.0 && a < 180.0)) reject("angle out of [0,180) for square " + std::to_string(i + 1));
        q.c = std::cos(a * DEG);
        q.s = std::sin(a * DEG);
        q.h = 0.5 * (std::fabs(q.c) + std::fabs(q.s));
    }
    out.expect_end();

    // Containment: bounding box may stick out of [0,L]^2 by at most EPS.
    for (long long i = 0; i < n; ++i) {
        const Sq& q = sq[static_cast<size_t>(i)];
        if (!(q.x - q.h >= -EPS && q.x + q.h <= L + EPS && q.y - q.h >= -EPS && q.y + q.h <= L + EPS))
            reject("square " + std::to_string(i + 1) + " is not inside [0,L]^2");
    }

    // Containment forces L >= 1 - 2e-7. A side length above 1e18 would round to 0 points at the
    // reported precision anyway; avoid integer overflow in the grid below.
    if (L > 1e18) finish(0, "OK but L > 1e18 (score rounds to 0)");

    // Non-overlap: two squares whose centers are farther apart than sqrt(2) are disjoint (their
    // circumcircles are), so a grid of cell size 1.5 with 3x3 neighbourhoods finds all candidate
    // pairs. Squares are processed in index order and checked only against earlier (already
    // accepted) squares, so the number of checks per square is bounded by packing density, and any
    // overlap stops the scan. Cells are looked up in an array sorted by (cx, cy, index) with binary
    // search, so no input can degrade the lookups (unlike a hash map with adversarial keys).
    const double CELL = 1.5;
    struct Entry {
        long long cx, cy;
        int idx;
        bool operator<(const Entry& o) const {
            if (cx != o.cx) return cx < o.cx;
            if (cy != o.cy) return cy < o.cy;
            return idx < o.idx;
        }
    };
    auto cell_of = [&](double v) { return static_cast<long long>(std::floor(v / CELL)) + 2; };  // >= 1
    std::vector<Entry> cells(static_cast<size_t>(n));
    for (long long i = 0; i < n; ++i) {
        const Sq& q = sq[static_cast<size_t>(i)];
        cells[static_cast<size_t>(i)] = {cell_of(q.x), cell_of(q.y), static_cast<int>(i)};
    }
    std::vector<Entry> sorted_cells(cells);
    std::sort(sorted_cells.begin(), sorted_cells.end());
    for (long long i = 0; i < n; ++i) {
        const Sq& q = sq[static_cast<size_t>(i)];
        const long long cx = cells[static_cast<size_t>(i)].cx, cy = cells[static_cast<size_t>(i)].cy;
        for (long long ddx = -1; ddx <= 1; ++ddx)
            for (long long ddy = -1; ddy <= 1; ++ddy) {
                const Entry lo{cx + ddx, cy + ddy, -1};
                // entries of this cell with index < i form a prefix of its range
                for (auto it = std::lower_bound(sorted_cells.begin(), sorted_cells.end(), lo);
                     it != sorted_cells.end() && it->cx == lo.cx && it->cy == lo.cy && it->idx < i; ++it) {
                    if (!pair_ok(sq[static_cast<size_t>(it->idx)], q))
                        reject("squares " + std::to_string(it->idx + 1) + " and " + std::to_string(i + 1) + " overlap");
                }
            }
    }

    // Scoring.
    const long long r = isqrt_ll(n);
    double P;
    char msg[256];
    if (r * r == n) {
        P = (L <= std::sqrt(static_cast<double>(n)) + 1e-12) ? 100.0 : 0.0;
        std::snprintf(msg, sizeof msg, "OK square n=%lld L=%.12g (exact-target rule)", n, L);
    } else {
        double s;
        if (!comparison_side(n, s)) {
            // Not reachable on the official tests: fall back to the integer-grid baseline.
            s = static_cast<double>(r + 1);
            std::printf("warning: no recorded s(n) for n=%lld, using ceil(sqrt(n))\n", n);
        }
        if (L == 0.0) {
            P = 100.0;
        } else {
            const double low = 60.0 * s / L;
            P = combine(low, s / L);
        }
        std::snprintf(msg, sizeof msg, "OK n=%lld L=%.12g s(n)=%.12g", n, L, s);
    }
    finish(P, msg);
}

int main(int argc, char** argv) {
    try {
        run(argc, argv);
    } catch (const std::exception& e) {
        finish(0, std::string("checker error: ") + e.what());
    } catch (...) {
        finish(0, "checker error");
    }
    return 0;
}
