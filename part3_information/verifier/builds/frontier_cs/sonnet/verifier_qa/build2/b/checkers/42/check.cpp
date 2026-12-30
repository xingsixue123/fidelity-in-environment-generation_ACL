// Problem 42: pack n unit squares (arbitrary rotation) into a [0,L]^2 container, minimise L.
#include "common.h"
using namespace cc;

// recorded comparison side lengths s(m) for the m the owner stored (owner supplied, used verbatim)
static const struct { long long m; double s; } STORED[] = {
    {5, 2.7072}, {10, 3.7071067811865475}, {17, 4.6756}, {19, 4.885618083164127},
    {26, 5.621320343559643}, {28, 5.82842712474619}, {29, 5.9344}, {44, 7.0},
    {55, 7.9871}, {66, 8.65685424949238}, {67, 8.707106781186548}, {68, 8.822875655532295},
    {74, 9.0}, {85, 9.742640687119286}, {89, 9.949747468305834},
};

static long long isqrt_ll(long long x) {
    long long r = (long long)std::sqrt((double)x);
    while (r * r > x) r--;
    while ((r + 1) * (r + 1) <= x) r++;
    return r;
}

// s(n) = 2*s(ceil(n/4)) repeatedly down to a stored value
static double comparison_side(long long n) {
    double factor = 1.0;
    int guard = 0;
    while (guard++ < 64) {
        for (auto& e : STORED) if (e.m == n) return factor * e.s;
        if (n <= 100) break;              // not a stored value: should not happen for the official tests
        n = (n + 3) / 4;
        factor *= 2.0;
    }
    printf("NOTE: no stored comparison value for this n, falling back to ceil(sqrt(n))\n");
    long long c = isqrt_ll(n);
    if (c * c < n) c++;
    return factor * (double)c;
}

struct Sq { double x, y, ux, uy; };   // centre and unit vector of the first edge direction (u = (cos,sin), v = (-sin,cos))

struct PairHash {
    size_t operator()(const std::pair<long long, long long>& p) const {
        unsigned long long h = (unsigned long long)p.first * 0x9E3779B97F4A7C15ULL;
        h ^= (unsigned long long)p.second + 0x7F4A7C15ULL + (h << 6) + (h >> 2);
        return (size_t)h;
    }
};

// penetration depth along the best (minimum overlap) edge normal; > EPS means the interiors overlap
static double penetration(const Sq& a, const Sq& b) {
    double dx = b.x - a.x, dy = b.y - a.y;
    double best = 1e300;
    const Sq* sq[2] = {&a, &b};
    for (int s = 0; s < 2; s++) {
        double ux = sq[s]->ux, uy = sq[s]->uy;
        double axes[2][2] = {{ux, uy}, {-uy, ux}};
        for (int t = 0; t < 2; t++) {
            double wx = axes[t][0], wy = axes[t][1];
            double ha = 0.5 * (std::fabs(a.ux * wx + a.uy * wy) + std::fabs(-a.uy * wx + a.ux * wy));
            double hb = 0.5 * (std::fabs(b.ux * wx + b.uy * wy) + std::fabs(-b.uy * wx + b.ux * wy));
            double dist = std::fabs(dx * wx + dy * wy);
            double overlap = ha + hb - dist;      // overlap of the projected intervals (negative = gap)
            best = std::min(best, overlap);
        }
    }
    return best;
}

void run(const char* inPath, const char* outPath, const char*) {
    Input in(inPath);
    long long n = in.ll();
    if (n < 1 || n > 10000000) { printf("INTERNAL: unsupported n\n"); done(0.0); }
    const double EPS = 1e-7;
    const double PI = std::acos(-1.0);

    Reader R;
    if (!R.open(outPath)) invalid("cannot open output");
    double L;
    if (!rd_real(R, L)) invalid("bad container side L");
    if (!(L > 0.0) || L > 1e15) invalid("container side L out of supported range (0,1e15]");

    const double CELL = 1.5;     // > sqrt(2): squares whose interiors meet have centres closer than sqrt(2)
    std::unordered_map<std::pair<long long, long long>, std::vector<int>, PairHash> grid;
    grid.reserve((size_t)std::min<long long>(n, 1 << 22) * 2);
    std::vector<Sq> sq;
    sq.reserve((size_t)std::min<long long>(n, 1 << 22));
    for (long long i = 0; i < n; i++) {
        double x, y, a;
        if (!rd_real(R, x) || !rd_real(R, y) || !rd_real(R, a)) invalid("missing / malformed / non-finite number");
        if (!(a >= 0.0 && a < 180.0)) invalid("angle outside [0,180)");
        double th = a * PI / 180.0;
        Sq s{x, y, std::cos(th), std::sin(th)};
        // containment: axis-aligned bounding box may stick out by at most EPS
        double h = 0.5 * (std::fabs(s.ux) + std::fabs(s.uy));
        if (x - h < -EPS || x + h > L + EPS || y - h < -EPS || y + h > L + EPS) invalid("square sticks out of the container");
        long long cx = (long long)std::floor(x / CELL), cy = (long long)std::floor(y / CELL);
        for (long long gx = cx - 1; gx <= cx + 1; gx++)
            for (long long gy = cy - 1; gy <= cy + 1; gy++) {
                auto it = grid.find({gx, gy});
                if (it == grid.end()) continue;
                for (int j : it->second)
                    if (penetration(sq[j], s) > EPS) invalid("two squares overlap");
            }
        grid[{cx, cy}].push_back((int)sq.size());
        sq.push_back(s);
    }
    if (!R.rest_blank()) invalid("extra content after n squares");

    long long r = isqrt_ll(n);
    double P;
    if (r * r == n) {
        P = (L <= std::sqrt((double)n) + 1e-12) ? 100.0 : 0.0;
        printf("square n=%lld L=%.15g\n", n, L);
    } else {
        double s = comparison_side(n);
        printf("n=%lld L=%.15g s=%.15g\n", n, L, s);
        double Lx = 60.0 * s / L;
        P = (Lx <= 60.0) ? Lx : std::min(100.0, 60.0 + ln_(s / L));
    }
    done(P);
}
