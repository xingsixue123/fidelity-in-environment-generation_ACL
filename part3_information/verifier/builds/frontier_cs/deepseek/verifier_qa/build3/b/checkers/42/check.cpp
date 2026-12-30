#include "common.hpp"

static const double EPS = 1e-7;
static const double PI = 3.141592653589793238462643383279502884;

struct Sq {
    double x, y, a;      // center and angle in degrees
    double ux, uy;       // first edge direction (unit)
    double vx, vy;       // second edge direction (unit)
    double c, s;         // cos/sin of the angle
};

static double eval_s(int n) {
    static const unordered_map<int,double> tab = {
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
        {89, 9.949747468305834}
    };
    unordered_map<int,double> memo;
    function<double(int)> rec = [&](int x) -> double {
        auto it = tab.find(x);
        if (it != tab.end()) return it->second;
        auto mit = memo.find(x);
        if (mit != memo.end()) return mit->second;
        if (x > 100) {
            double z = 2.0 * rec((x + 3) / 4);
            memo[x] = z;
            return z;
        }
        // Not used by the official tests.  Keep a deterministic fallback.
        double z = ceil(sqrt((double)x));
        memo[x] = z;
        return z;
    };
    return rec(n);
}

int main(int argc, char** argv) {
    if (argc < 3) { print_points(0); return 0; }
    long long nll = 0;
    {
        ifstream in(argv[1]);
        if (!(in >> nll)) { print_points(0); return 0; }
    }
    if (nll < 1 || nll > 100000) { print_points(0); return 0; }
    int n = (int)nll;

    string data;
    if (!read_whole_file(argv[2], data)) { print_points(0); return 0; }
    Tokenizer tok(data);
    string t;
    if (!tok.next(t)) { print_points(0); return 0; }
    double L;
    if (!parse_real_decimal(t, L) || L < 0.0) { print_points(0); return 0; }

    vector<Sq> sq(n);
    for (int i = 0; i < n; ++i) {
        string sx, sy, sa;
        if (!tok.next(sx) || !tok.next(sy) || !tok.next(sa)) { print_points(0); return 0; }
        double x, y, a;
        if (!parse_real_decimal(sx, x) || !parse_real_decimal(sy, y) ||
            !parse_real_decimal(sa, a)) { print_points(0); return 0; }
        if (a < -1e-9 || a >= 180.0) { print_points(0); return 0; }
        if (a < 0.0) a = 0.0;
        double rad = a * PI / 180.0;
        Sq q;
        q.x = x; q.y = y; q.a = a;
        q.c = cos(rad); q.s = sin(rad);
        q.ux = q.c;  q.uy = q.s;
        q.vx = -q.s; q.vy = q.c;
        sq[i] = q;
    }
    string extra;
    if (tok.next(extra)) { print_points(0); return 0; }

    // Containment: axis-aligned bounding box violation at most EPS.
    for (auto& q : sq) {
        if (!isfinite(q.x) || !isfinite(q.y)) { print_points(0); return 0; }
        double hx = 0.5 * (fabs(q.c) + fabs(q.s));
        double hy = hx;
        double v = 0.0;
        v = max(v, -((q.x - hx)));
        v = max(v, (q.x + hx) - L);
        v = max(v, -((q.y - hy)));
        v = max(v, (q.y + hy) - L);
        if (v > EPS) { print_points(0); return 0; }
    }

    auto overlaps_ok = [&](const Sq& p, const Sq& q) -> bool {
        double dx = p.x - q.x, dy = p.y - q.y;
        double axes[4][2] = {
            {p.ux, p.uy}, {p.vx, p.vy},
            {q.ux, q.uy}, {q.vx, q.vy}
        };
        // Bounding-circle early exit (centre distance >= sqrt(2) implies
        // that the interiors cannot overlap).
        double d2 = dx * dx + dy * dy;
        if (d2 >= 2.0 + 1e-12) return true;
        for (int k = 0; k < 4; ++k) {
            double ax = axes[k][0], ay = axes[k][1];
            double h1 = 0.5 * (fabs(p.c * ax + p.s * ay) + fabs(-p.s * ax + p.c * ay));
            double h2 = 0.5 * (fabs(q.c * ax + q.s * ay) + fabs(-q.s * ax + q.c * ay));
            double proj = fabs(dx * ax + dy * ay);
            if (h1 + h2 - proj <= EPS) return true;
        }
        return false;
    };

    // Spatial hash with cell side sqrt(2).  Any pair that could overlap has
    // cell coordinates differing by at most one (or equal, for very large
    // coordinates where +-1 is not representable as a double).
    struct Key {
        uint64_t a, b;
        bool operator==(const Key& o) const { return a == o.a && b == o.b; }
    };
    struct KeyHash {
        size_t operator()(const Key& k) const {
            uint64_t x = k.a ^ (k.b + 0x9e3779b97f4a7c15ULL + (k.a << 6) + (k.a >> 2));
            x ^= x >> 33; x *= 0xff51afd7ed558ccdULL; x ^= x >> 33;
            return (size_t)x;
        }
    };
    auto bits = [](double d) -> uint64_t {
        uint64_t u; memcpy(&u, &d, sizeof(u)); return u;
    };
    const double CELL = sqrt(2.0);
    unordered_map<Key, vector<int>, KeyHash> grid;
    grid.reserve((size_t)n * 2 + 10);
    for (int i = 0; i < n; ++i) {
        double qx = floor(sq[i].x / CELL);
        double qy = floor(sq[i].y / CELL);
        if (qx == 0.0) qx = 0.0;  // normalise -0.0
        if (qy == 0.0) qy = 0.0;
        Key base{bits(qx), bits(qy)};
        for (int ox = -1; ox <= 1; ++ox) {
            for (int oy = -1; oy <= 1; ++oy) {
                Key key{bits(qx + (double)ox), bits(qy + (double)oy)};
                auto it = grid.find(key);
                if (it == grid.end()) continue;
                for (int j : it->second) {
                    if (!overlaps_ok(sq[i], sq[j])) { print_points(0); return 0; }
                }
            }
        }
        grid[base].push_back(i);
    }

    // Scoring.
    long long r = (long long)llround(sqrt((long double)n));
    bool is_square = (r * r == n);
    double P;
    if (is_square) {
        double target = sqrt((double)n);
        P = (L <= target + 1e-12) ? 100.0 : 0.0;
    } else {
        double s = eval_s(n);
        if (L == 0.0) P = 100.0;
        else {
            double low = 60.0 * s / L;
            if (low <= 60.0) P = max(0.0, low);
            else P = min(100.0, 60.0 + log(s / L));
        }
    }
    print_points(P);
    return 0;
}
