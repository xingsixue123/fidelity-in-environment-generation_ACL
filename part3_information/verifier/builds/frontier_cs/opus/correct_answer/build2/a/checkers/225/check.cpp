// Checker for problem 225 (set merging with g(S_u) < f(S_v)).
// Sets are tracked by (min, max, size, two independent random 64-bit additive hashes).
// Merges are disjoint (all elements of S_u are below all of S_v), so hashes simply add.
#include "chk.h"
using namespace chk;

static const long long MAXCNT = 2200000;

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check in out [ref]");
    Reader in(argv[1]), out(argv[2]);
    long long n, q;
    if (!in.readInt(n, 1, 1 << 12) || !in.readInt(q, 1, 1 << 16)) finish(0, "bad input");
    std::vector<int> a(n + 1);
    for (long long i = 1; i <= n; i++) { long long t; in.readInt(t, 1, n); a[i] = (int)t; }
    std::vector<int> L(q), R(q);
    for (long long i = 0; i < q; i++) { long long l, r; in.readInt(l, 1, n); in.readInt(r, l, n); L[i] = (int)l; R[i] = (int)r; }

    std::mt19937_64 rng(0x5eed2250c0ffeeULL);
    std::vector<uint64_t> hv1(n + 1), hv2(n + 1);
    for (long long v = 1; v <= n; v++) { hv1[v] = rng(); hv2[v] = rng(); }

    long long cntE;
    if (!out.readInt(cntE, n, MAXCNT)) fail("cnt_E missing or not in [n, 2.2e6]");
    std::vector<uint16_t> fmin(cntE + 1), gmax(cntE + 1), sz(cntE + 1);
    std::vector<uint64_t> h1(cntE + 1), h2(cntE + 1);
    for (long long i = 1; i <= n; i++) {
        fmin[i] = gmax[i] = (uint16_t)a[i]; sz[i] = 1; h1[i] = hv1[a[i]]; h2[i] = hv2[a[i]];
    }
    for (long long c = n + 1; c <= cntE; c++) {
        long long u, v;
        if (!out.readInt(u, 1, c - 1) || !out.readInt(v, 1, c - 1))
            fail("operation " + std::to_string(c - n) + ": indices missing or out of range");
        if (!(gmax[u] < fmin[v])) fail("operation " + std::to_string(c - n) + ": g(S_u) < f(S_v) violated");
        fmin[c] = fmin[u]; gmax[c] = gmax[v]; sz[c] = (uint16_t)(sz[u] + sz[v]);
        h1[c] = h1[u] + h1[v]; h2[c] = h2[u] + h2[v];
    }
    // expected sets via prefix sums / sparse-table free O(n^2)-safe range min/max (n <= 4096)
    std::vector<uint64_t> p1(n + 1, 0), p2(n + 1, 0);
    for (long long i = 1; i <= n; i++) { p1[i] = p1[i - 1] + hv1[a[i]]; p2[i] = p2[i - 1] + hv2[a[i]]; }
    int LOG = 1; while ((1 << LOG) <= n) LOG++;
    std::vector<std::vector<int>> mn(LOG, std::vector<int>(n + 2)), mx(LOG, std::vector<int>(n + 2));
    for (long long i = 1; i <= n; i++) mn[0][i] = mx[0][i] = a[i];
    for (int k = 1; k < LOG; k++)
        for (long long i = 1; i + (1LL << k) - 1 <= n; i++) {
            mn[k][i] = std::min(mn[k - 1][i], mn[k - 1][i + (1 << (k - 1))]);
            mx[k][i] = std::max(mx[k - 1][i], mx[k - 1][i + (1 << (k - 1))]);
        }
    for (long long i = 0; i < q; i++) {
        long long k;
        if (!out.readInt(k, 1, cntE)) fail("answer k_" + std::to_string(i + 1) + " missing or out of range");
        int l = L[i], r = R[i], len = r - l + 1;
        int lg = 31 - __builtin_clz(len);
        int emn = std::min(mn[lg][l], mn[lg][r - (1 << lg) + 1]);
        int emx = std::max(mx[lg][l], mx[lg][r - (1 << lg) + 1]);
        if (sz[k] != len || fmin[k] != emn || gmax[k] != emx || h1[k] != p1[r] - p1[l - 1] || h2[k] != p2[r] - p2[l - 1])
            fail("set S_" + std::to_string(k) + " does not equal requirement " + std::to_string(i + 1));
    }
    if (!out.atEof()) fail("extra data after the answers");
    double x = (double)cntE, A = 880000.0;
    double Plow = 100.0 * (1.0 - x / 2200000.0);
    double p;
    if (x == 0) p = 100;
    else if (Plow <= 60) p = std::max(0.0, Plow);
    else p = std::min(100.0, 60 + std::log(A / x));
    finish(p, "OK cnt_E=" + std::to_string(cntE));
}
