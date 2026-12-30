// Problem 42: unit squares (rotations allowed) in a square container. Usage: check <input> <output> <ref>
// ref file: single real = comparison side length s(n) for non-square n.
#include "common.h"

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    long long n;
    {
        FILE* f = fopen(argv[1], "r");
        if (!f || fscanf(f, "%lld", &n) != 1 || n < 1 || n > 10000000) finish(0, "bad input file");
        fclose(f);
    }
    long long sq = (long long)llround(sqrt((double)n));
    while (sq * sq > n) --sq;
    while ((sq + 1) * (sq + 1) <= n) ++sq;
    bool isSquare = sq * sq == n;
    double s = -1;
    if (argc >= 4) {
        vector<string> rt;
        if (readRefTokens(argv[3], rt)) { double v; if (parseReal(rt[0], v) && v > 0) s = v; }
    }
    if (!(s > 0)) s = ceil(sqrt((double)n));   // fallback: plain grid side

    Buf ob = readFile(argv[2], 64u << 20);
    if (!ob.ok) fail("cannot open output");
    if (ob.tooBig) fail("output too large");
    Toks tk(ob);
    string_view t;
    double Lc;
    if (!tk.next(t) || !parseReal(t, Lc)) fail("L is not a finite real");
    if (!(Lc > 0) || Lc > 1e9) fail("L out of range");
    vector<double> X(n), Y(n), C(n), S(n);
    const double EPS = 1e-7;
    const double PI = acos(-1.0);
    for (long long i = 0; i < n; ++i) {
        double x, y, a;
        if (!tk.next(t) || !parseReal(t, x)) fail("missing/invalid x");
        if (!tk.next(t) || !parseReal(t, y)) fail("missing/invalid y");
        if (!tk.next(t) || !parseReal(t, a)) fail("missing/invalid angle");
        if (!(a >= 0.0 && a < 180.0)) fail("angle not in [0,180)");
        double th = a * PI / 180.0;
        double c = cos(th), sn = sin(th);
        double h = 0.5 * (fabs(c) + fabs(sn));
        if (x - h < -EPS || x + h > Lc + EPS || y - h < -EPS || y + h > Lc + EPS) fail("square leaves the container");
        X[i] = x; Y[i] = y; C[i] = c; S[i] = sn;
    }
    if (!tk.atEnd()) fail("extra tokens after n squares");
    // spatial hash, cell size 1.5
    const double CELL = 1.5;
    unordered_map<long long, vector<int>> grid;
    grid.reserve(n * 2 + 16);
    auto cellOf = [&](double v) { return (long long)floor(v / CELL); };
    for (long long i = 0; i < n; ++i) {
        long long cx = cellOf(X[i]), cy = cellOf(Y[i]);
        long long key = (cx + 2000000000LL) * 4000000007LL + (cy + 2000000000LL);
        auto& v = grid[key];
        v.push_back((int)i);
        if (v.size() > 9) fail("too many squares in one cell (overlap)");
    }
    auto overlapsTooMuch = [&](int i, int j) {
        double dx = X[j] - X[i], dy = Y[j] - Y[i];
        if (dx * dx + dy * dy > 2.0 + 1e-6) return false;   // farther than the diagonal: cannot overlap
        double axes[4][2] = {{C[i], S[i]}, {-S[i], C[i]}, {C[j], S[j]}, {-S[j], C[j]}};
        double best = -1e300;
        for (int k = 0; k < 4; ++k) {
            double ax = axes[k][0], ay = axes[k][1];
            double proj = fabs(ax * dx + ay * dy);
            double r1 = 0.5 * (fabs(ax * C[i] + ay * S[i]) + fabs(-ax * S[i] + ay * C[i]));
            double r2 = 0.5 * (fabs(ax * C[j] + ay * S[j]) + fabs(-ax * S[j] + ay * C[j]));
            best = max(best, proj - r1 - r2);
        }
        return best < -EPS;
    };
    for (long long i = 0; i < n; ++i) {
        long long cx = cellOf(X[i]), cy = cellOf(Y[i]);
        for (long long ox = -1; ox <= 1; ++ox)
            for (long long oy = -1; oy <= 1; ++oy) {
                long long key = (cx + ox + 2000000000LL) * 4000000007LL + (cy + oy + 2000000000LL);
                auto it = grid.find(key);
                if (it == grid.end()) continue;
                for (int j : it->second)
                    if (j > i && overlapsTooMuch((int)i, j)) fail("two squares overlap");
            }
    }
    double P;
    if (isSquare) P = (Lc <= (double)sq + 1e-12) ? 100.0 : 0.0;
    else {
        double Lx = 60.0 * s / Lc;
        if (Lx <= 60.0) P = Lx;
        else P = min(100.0, 60.0 + log(s / Lc));
    }
    char msg[300];
    snprintf(msg, sizeof msg, "valid: L=%.9f s=%.9f n=%lld", Lc, s, n);
    finish(P, msg);
}
