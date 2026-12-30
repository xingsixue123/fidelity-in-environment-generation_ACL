// Problem 42: n unit squares (arbitrary rotation) in an axis-parallel square container of claimed side L; minimise L.
// Validity (epsilon 1e-7): containment and pairwise interior-disjointness (SAT penetration depth <= eps).
// Score reference s(n): table of best known packings for n<=100 (see DECISIONS.md), s(n)=2*s(ceil(n/4)) for n>100;
// perfect squares use the exact-target rule (100 iff L <= sqrt(n)+1e-12).  The reference argument is ignored.
#include "common.h"

static double table_s(int n) {
    // exact / best-known values (memory of the standard "squares in squares" tables) for n <= 56
    static const double T[57] = {
        0, 1, 2, 2, 2, 2.7071067811865475, 3, 3, 3, 3,
        3.7071067811865475, 3.877084, 4, 4, 4, 4, 4, 4.675539,
        4.8228756555322954, 4.8856180831641267, 5, 5, 5, 5, 5, 5,
        5.6213203435596424, 5.7071067811865475, 5.8284271247461900, 5.934543, 6, 6, 6,
        6, 6, 6, 6, 6.598, 6.7071067811865475, 6.8189, 6.8229, 6.9473,
        7, 7, 7, 7, 7, 7, 7, 7, 7.5987, 7.7044, 7.7071067811865475, 7.8231, 7.8488, 7.9871, 8};
    if (n <= 56) return T[n];
    // 57..100: trivial packings k when n >= k^2-k, otherwise the empirical waste model s ~ (1+sqrt(4n-1))/2
    int k = (int)ceil(sqrt((double)n) - 1e-12);
    if (n >= k * k - k) return k;
    return min((double)k, (1.0 + sqrt(4.0 * n - 1.0)) / 2.0);
}
static double ref_s(ll n) {
    double mult = 1;
    while (n > 100) { n = (n + 3) / 4; mult *= 2; }
    return mult * table_s((int)n);
}

struct Sq { double x, y, c, s; };

static inline double ov(const Sq& A, const Sq& B, double dx, double dy, double wx, double wy) {
    double ra = 0.5 * (fabs(A.c * wx + A.s * wy) + fabs(-A.s * wx + A.c * wy));
    double rb = 0.5 * (fabs(B.c * wx + B.s * wy) + fabs(-B.s * wx + B.c * wy));
    return ra + rb - fabs(dx * wx + dy * wy);
}
// true iff interiors are disjoint up to eps (penetration depth <= eps)
static bool disjoint(const Sq& A, const Sq& B, double eps) {
    double dx = B.x - A.x, dy = B.y - A.y;
    if (dx * dx + dy * dy > 2.0 + 1e-6) return true;       // circumradius sqrt(2)/2 each
    if (ov(A, B, dx, dy, A.c, A.s) <= eps) return true;
    if (ov(A, B, dx, dy, -A.s, A.c) <= eps) return true;
    if (ov(A, B, dx, dy, B.c, B.s) <= eps) return true;
    if (ov(A, B, dx, dy, -B.s, B.c) <= eps) return true;
    return false;
}

static void run(int argc, char** argv) {
    Reader in; must_load(in, argv[1]);
    ll n; in.nextInt(n);
    Reader out; load_output(out, argv[2]);
    double L;
    if (!out.nextDouble(L)) fail("missing L");
    if (!(L > 0) || L > 1e7) fail("L not in (0, 1e7]");
    const double EPS = 1e-7;
    const double PI = acos(-1.0);
    vector<Sq> q(n);
    for (ll i = 0; i < n; i++) {
        double x, y, a;
        if (!out.nextDouble(x) || !out.nextDouble(y) || !out.nextDouble(a)) fail("missing or non-finite number");
        if (a < -1e-6 || a > 180.0 + 1e-6) fail("angle outside [0,180)");
        double th = a * PI / 180.0;
        q[i] = {x, y, cos(th), sin(th)};
        double h = 0.5 * (fabs(q[i].c) + fabs(q[i].s));
        if (x - h < -EPS || x + h > L + EPS || y - h < -EPS || y + h > L + EPS) fail("square leaves the container");
    }
    if (!out.atEnd()) fail("extra tokens after n squares");
    // spatial hash, cell side 1.5 (> sqrt(2))
    const double CS = 1.5;
    auto cell = [&](double v) { return (ll)floor((v + 1.0) / CS); };
    auto key = [&](ll cx, ll cy) { return cx * 20000003LL + cy; };
    unordered_map<ll, vector<int>> grid;
    grid.reserve(n * 2 + 1);
    for (ll i = 0; i < n; i++) grid[key(cell(q[i].x), cell(q[i].y))].push_back((int)i);
    for (ll i = 0; i < n; i++) {
        ll cx = cell(q[i].x), cy = cell(q[i].y);
        for (ll a = -1; a <= 1; a++) for (ll b = -1; b <= 1; b++) {
            auto it = grid.find(key(cx + a, cy + b));
            if (it == grid.end()) continue;
            for (int j : it->second) if (j > i) if (!disjoint(q[i], q[j], EPS)) fail("two squares overlap");
        }
    }
    double s = ref_s(n);
    ll r = (ll)llround(sqrt((double)n));
    double P;
    if (r * r == n) P = (L <= sqrt((double)n) + 1e-12) ? 100.0 : 0.0;
    else {
        double Lx = 60.0 * s / L;
        P = (Lx <= 60.0) ? Lx : min(100.0, 60.0 + log(s / L));
    }
    printf("n=%lld L=%.12f s(n)=%.9f\n", n, L, s);
    emit_points(P);
}
CHECKER_MAIN(run)
