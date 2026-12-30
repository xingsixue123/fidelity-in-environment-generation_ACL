// Checker for problem 42: packing n unit squares (rotatable) into the smallest square.
#include <unordered_map>

#include "checklib.h"

using namespace chk;

static const double EPS = 1e-7;

// Recorded comparison side lengths s(m) (supplied by the environment owner).
static bool recorded(long long m, double &s) {
    static const struct {
        long long m;
        double s;
    } T[] = {{5, 2.7072},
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
             {89, 9.949747468305834}};
    for (auto &t : T)
        if (t.m == m) {
            s = t.s;
            return true;
        }
    return false;
}

// s(n): recorded value for n <= 100, s(n) = 2*s(ceil(n/4)) for n > 100.
static bool compSide(long long n, double &s) {
    double mult = 1.0;
    while (n > 100) {
        n = (n + 3) / 4;
        mult *= 2.0;
    }
    double b;
    if (!recorded(n, b)) return false;
    s = mult * b;
    return true;
}

static bool isSquare(long long n, long long &r) {
    r = (long long)std::llround(std::sqrt((double)n));
    while (r * r > n) --r;
    while ((r + 1) * (r + 1) <= n) ++r;
    return r * r == n;
}

int main(int argc, char **argv) {
    usageCheck(argc);
    Reader in(argv[1]);
    long long n;
    if (!in.readLooseInt(n) || n < 1 || n > 100000) finish(0.0, "bad test input");

    long long root;
    bool square = isSquare(n, root);
    double s = 0;
    if (!square && !compSide(n, s))
        finish(0.0, fmt("no recorded comparison value reachable for n=%lld (checker misconfigured)", n));

    Reader out(argv[2]);
    checkOutputFile(out);
    double L;
    if (out.readReal(L) != TOK_OK) reject("first token must be a finite real L");
    std::vector<double> X(n), Y(n), A(n);
    for (long long i = 0; i < n; ++i) {
        if (out.readReal(X[i]) != TOK_OK || out.readReal(Y[i]) != TOK_OK || out.readReal(A[i]) != TOK_OK)
            reject(fmt("square %lld: missing or malformed real number", i + 1));
        if (!(A[i] >= 0.0 && A[i] < 180.0)) reject(fmt("square %lld: angle %.17g not in [0,180)", i + 1, A[i]));
    }
    if (!out.atEOF()) reject("extra content after the n squares");

    // Scoring helpers.
    auto pointsFor = [&](double x) -> double {
        if (square) return (x <= std::sqrt((double)n) + 1e-12) ? 100.0 : 0.0;
        if (x == 0.0) return 100.0;
        double low = 60.0 * s / x;
        return bandScore(low, s / x);
    };

    // A claimed side above 1e15 scores below 1e-10 points (printed as 0) whether or not the
    // packing is valid; skip the geometry (cell indices would overflow).
    if (L > 1e15) finish(0.0, fmt("L=%.6g too large; score < 1e-10 in any case", L));

    std::vector<double> cs(n), sn(n);
    const double PI = std::acos(-1.0);
    for (long long i = 0; i < n; ++i) {
        double t = A[i] * PI / 180.0;
        cs[i] = std::cos(t);
        sn[i] = std::sin(t);
        // Axis-aligned bounding box half-extent.
        double h = 0.5 * (std::fabs(cs[i]) + std::fabs(sn[i]));
        if (!(X[i] - h >= -EPS && X[i] + h <= L + EPS && Y[i] - h >= -EPS && Y[i] + h <= L + EPS))
            reject(fmt("square %lld sticks out of the container [0,L]^2 by more than 1e-7", i + 1));
    }

    // Separating-axis test with penetration tolerance EPS: the pair is accepted if on at least
    // one of the four edge normals the projections overlap by at most EPS.
    auto disjoint = [&](long long i, long long j) -> bool {
        double dx = X[j] - X[i], dy = Y[j] - Y[i];
        double cdot = cs[i] * cs[j] + sn[i] * sn[j];   // cos(aj - ai)
        double sdot = cs[i] * sn[j] - sn[i] * cs[j];   // sin(aj - ai)
        double reach = 0.5 + 0.5 * (std::fabs(cdot) + std::fabs(sdot)) - EPS;
        // axes of i
        if (std::fabs(dx * cs[i] + dy * sn[i]) >= reach) return true;
        if (std::fabs(-dx * sn[i] + dy * cs[i]) >= reach) return true;
        // axes of j
        if (std::fabs(dx * cs[j] + dy * sn[j]) >= reach) return true;
        if (std::fabs(-dx * sn[j] + dy * cs[j]) >= reach) return true;
        return false;
    };

    // Spatial hash: two squares can only overlap if their centres are closer than sqrt(2).
    const double CELL = 1.5;
    struct CellHash {
        size_t operator()(const std::pair<long long, long long> &p) const {
            unsigned long long z = (unsigned long long)p.first * 0x9E3779B97F4A7C15ULL ^
                                   ((unsigned long long)p.second + 0x632BE59BD9B4E019ULL);
            z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
            z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
            return (size_t)(z ^ (z >> 31));
        }
    };
    std::unordered_map<std::pair<long long, long long>, std::vector<int>, CellHash> grid;
    grid.reserve((size_t)n * 2 + 16);
    auto key = [](long long cx, long long cy) { return std::make_pair(cx, cy); };
    for (long long i = 0; i < n; ++i) {
        long long cx = (long long)std::floor(X[i] / CELL), cy = (long long)std::floor(Y[i] / CELL);
        for (long long ddx = -1; ddx <= 1; ++ddx)
            for (long long ddy = -1; ddy <= 1; ++ddy) {
                auto it = grid.find(key(cx + ddx, cy + ddy));
                if (it == grid.end()) continue;
                for (int j : it->second)
                    if (!disjoint(j, i)) reject(fmt("squares %d and %lld overlap", j + 1, i + 1));
            }
        grid[key(cx, cy)].push_back((int)i);
    }

    double P = pointsFor(L);
    if (square)
        finish(P, fmt("OK: n=%lld is a square; L=%.12f, target sqrt(n)=%lld", n, L, root));
    finish(P, fmt("OK: n=%lld, L=%.12f, s(n)=%.12f", n, L, s));
}
