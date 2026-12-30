// Problem 27: rectangle-free point set in an n x m grid; maximise number of points.
#include "common.h"

static void run(int argc, char** argv) {
    Reader in; must_load(in, argv[1]);
    ll n, m;
    if (!in.nextInt(n) || !in.nextInt(m)) { printf("bad input\n"); emit_points(0); return; }
    Reader out; load_output(out, argv[2]);
    ll k;
    if (!out.nextInt(k)) fail("missing k");
    if (k < 0 || k > n * m) fail("k out of range");
    // lines = the longer dimension, cols = the shorter one (<= 316) so that the pair table is small
    bool swp = (m > n);
    ll R = swp ? m : n, C = swp ? n : m;
    vector<vector<int>> rows(R);
    for (ll i = 0; i < k; i++) {
        ll r, c;
        if (!out.nextInt(r) || !out.nextInt(c)) fail("truncated point list");
        if (r < 1 || r > n || c < 1 || c > m) fail("point out of range");
        if (swp) swap(r, c);
        rows[r - 1].push_back((int)(c - 1));
    }
    if (!out.atEnd()) fail("extra tokens after the point list");
    vector<char> seen((size_t)C * C, 0);
    for (ll r = 0; r < R; r++) {
        auto& v = rows[r];
        sort(v.begin(), v.end());
        for (size_t i = 1; i < v.size(); i++) if (v[i] == v[i - 1]) fail("duplicate point");
        for (size_t i = 0; i < v.size(); i++)
            for (size_t j = i + 1; j < v.size(); j++) {
                size_t id = (size_t)v[i] * C + v[j];
                if (seen[id]) fail("axis-parallel rectangle found");
                seen[id] = 1;
            }
    }
    long double sm = sqrtl((long double)m), sn = sqrtl((long double)n);
    long double u1 = n * sm + m, u2 = m * sn + n, u3 = (long double)n * m;
    long double U = floorl(min(u1, min(u2, u3)) + 1e-9L);
    if (U < 1) U = 1;
    double x = (double)k;
    double L = 100.0 * min(1.0L, max(0.0L, (long double)x / (1.5L * U)));
    double P;
    if (L <= 60.0) P = L;
    else P = min(100.0, 60.0 + (double)logl((long double)x / (0.9L * U)));
    printf("n=%lld m=%lld k=%lld U=%.0Lf\n", n, m, k, U);
    emit_points(P);
}
CHECKER_MAIN(run)
