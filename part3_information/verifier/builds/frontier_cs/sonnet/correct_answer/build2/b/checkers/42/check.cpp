// Problem 42: pack n unit squares (rotations allowed) in an axis-parallel square of side L.
// Reference file: one real number s(n) = comparison side length stored with the test.
// If the reference is missing, s(n) is rebuilt from the embedded table (n<=100) / the 2*s(ceil(n/4)) rule.
#include "common.h"
#include <map>
#include <unordered_map>

static const double EPS = 1e-7;

#include "ref_table.h"

int main(int argc, char** argv) {
    if (argc < 3) { emit_points(0); return 0; }
    FILE* fi = fopen(argv[1], "rb");
    if (!fi) reject("cannot open input");
    ll n;
    if (fscanf(fi, "%lld", &n) != 1 || n < 1) reject("bad input");
    fclose(fi);
    double S = -1;
    if (argc >= 4) {
        auto v = read_all_tokens(argv[3]);
        if (!v.empty()) parse_double(v[0].c_str(), S);
    }
    if (!(S > 0)) S = refS(n);
    FILE* fo = fopen(argv[2], "rb");
    if (!fo) reject("cannot open output");
    Tok tk(fo);
    double L;
    if (!tk.next() || tk.tooLong || !parse_double(tk.tok, L)) reject("L missing or malformed");
    if (!(L > 0)) reject("L must be positive");
    std::vector<double> X(n), Y(n), C(n), Sn(n);
    for (ll i = 0; i < n; i++) {
        double x, y, a;
        if (!tk.next() || tk.tooLong || !parse_double(tk.tok, x)) reject("missing/malformed x");
        if (!tk.next() || tk.tooLong || !parse_double(tk.tok, y)) reject("missing/malformed y");
        if (!tk.next() || tk.tooLong || !parse_double(tk.tok, a)) reject("missing/malformed angle");
        if (!(a >= 0.0 && a < 180.0)) reject("angle outside [0,180)");
        X[i] = x; Y[i] = y;
        double r = a * M_PI / 180.0;
        C[i] = cos(r); Sn[i] = sin(r);
    }
    if (!tk.atEOF()) reject("extra tokens after n squares");
    if (L > 1e7) { printf("absurdly large L\n"); finish(0.0); }
    // containment
    for (ll i = 0; i < n; i++) {
        double h = 0.5 * (fabs(C[i]) + fabs(Sn[i]));
        double viol = std::max(std::max(h - X[i], X[i] + h - L), std::max(h - Y[i], Y[i] + h - L));
        if (viol > EPS) { printf("square %lld sticks out by %.3g\n", i + 1, viol); reject("containment violated"); }
    }
    // non-overlap: grid broad phase + SAT penetration depth
    const double CS = 1.5;
    std::vector<std::pair<ll, int>> keys(n);
    auto cellOf = [&](double v) { return (ll)floor(v / CS); };
    const ll K = 1LL << 30;
    for (ll i = 0; i < n; i++) {
        ll cx = cellOf(X[i]), cy = cellOf(Y[i]);
        keys[i] = {cx * K + cy, (int)i};
    }
    std::sort(keys.begin(), keys.end());
    auto range = [&](ll key, size_t& lo, size_t& hi) {
        lo = std::lower_bound(keys.begin(), keys.end(), std::make_pair(key, -1)) - keys.begin();
        hi = std::lower_bound(keys.begin(), keys.end(), std::make_pair(key, (int)INT_MAX)) - keys.begin();
    };
    auto pen = [&](int i, int j) -> double {
        double dx = X[j] - X[i], dy = Y[j] - Y[i];
        double ax[4][2] = {{C[i], Sn[i]}, {-Sn[i], C[i]}, {C[j], Sn[j]}, {-Sn[j], C[j]}};
        double best = 1e18;
        for (int k = 0; k < 4; k++) {
            double wx = ax[k][0], wy = ax[k][1];
            double ri = 0.5 * (fabs(C[i] * wx + Sn[i] * wy) + fabs(-Sn[i] * wx + C[i] * wy));
            double rj = 0.5 * (fabs(C[j] * wx + Sn[j] * wy) + fabs(-Sn[j] * wx + C[j] * wy));
            double ov = ri + rj - fabs(dx * wx + dy * wy);
            if (ov < best) best = ov;
            if (best <= 0) return best;
        }
        return best;
    };
    size_t p = 0;
    while (p < keys.size()) {
        size_t q = p;
        while (q < keys.size() && keys[q].first == keys[p].first) q++;
        int i0 = keys[p].second;
        ll cx = cellOf(X[i0]), cy = cellOf(Y[i0]);
        for (ll ddx = -1; ddx <= 1; ddx++)
            for (ll ddy = -1; ddy <= 1; ddy++) {
                ll nx = cx + ddx, ny = cy + ddy;
                size_t lo, hi;
                range(nx * K + ny, lo, hi);
                for (size_t a = p; a < q; a++)
                    for (size_t b = lo; b < hi; b++) {
                        int i = keys[a].second, j = keys[b].second;
                        if (i >= j) continue;
                        double dx = X[j] - X[i], dy = Y[j] - Y[i];
                        if (dx * dx + dy * dy > 2.0 + 1e-6) continue;   // circumradius sqrt(2)/2 each
                        if (pen(i, j) > EPS) {
                            printf("squares %d and %d overlap (depth %.3g)\n", i + 1, j + 1, pen(i, j));
                            reject("overlapping squares");
                        }
                    }
            }
        p = q;
    }
    // scoring
    ll rt = (ll)llround(sqrt((double)n));
    double P;
    if (rt * rt == n) {
        P = (L <= sqrt((double)n) + 1e-12) ? 100.0 : 0.0;
    } else {
        double Lx = 60.0 * S / L;
        if (Lx <= 60.0) P = Lx;
        else P = std::min(100.0, 60.0 + log(S / L));
    }
    printf("n=%lld L=%.9f ref s(n)=%.9f\n", n, L, S);
    finish(P);
}
