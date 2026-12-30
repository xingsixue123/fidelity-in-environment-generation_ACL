// Checker for problem 225 (build required range-sets by merging value-separated sets).
// Every set is represented by (min, max, size, two independent 64-bit random-sum hashes).
// Merges only combine disjoint sets (g(A) < f(B)), so hashes/sizes simply add up.
#include "common.h"
#include <algorithm>
using namespace chk;

static uint64_t splitmix(uint64_t& s) {
    uint64_t z = (s += 0x9E3779B97F4A7C15ULL);
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
    return z ^ (z >> 31);
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <input> <output> [ref]");
    Reader in(argv[1]);
    long long n, q;
    if (!in.readInt(n, 1, 1 << 20) || !in.readInt(q, 1, 1 << 22)) finish(0, "bad input file");
    std::vector<int> a(n + 1);
    for (long long i = 1; i <= n; ++i) { long long v; if (!in.readInt(v, 1, n)) finish(0, "bad input file"); a[i] = (int)v; }
    std::vector<int> ql(q), qr(q);
    for (long long i = 0; i < q; ++i) {
        long long l, r;
        if (!in.readInt(l, 1, n) || !in.readInt(r, l, n)) finish(0, "bad input file");
        ql[i] = (int)l; qr[i] = (int)r;
    }

    // random keys per value (seed independent of contestant output)
    uint64_t seed = 0x5DEECE66DULL ^ ((uint64_t)n * 1000003ULL) ^ ((uint64_t)q << 32);
    for (long long i = 1; i <= std::min<long long>(n, 64); ++i) seed = seed * 31 + (uint64_t)a[i];
    std::vector<uint64_t> k1(n + 1), k2(n + 1);
    for (long long v = 1; v <= n; ++v) { k1[v] = splitmix(seed); k2[v] = splitmix(seed); }
    // prefix hashes over positions
    std::vector<uint64_t> P1(n + 1, 0), P2(n + 1, 0);
    for (long long i = 1; i <= n; ++i) { P1[i] = P1[i - 1] + k1[a[i]]; P2[i] = P2[i - 1] + k2[a[i]]; }
    // sparse tables for range min / max of values
    int LOG = 1;
    while ((1LL << LOG) <= n) ++LOG;
    std::vector<std::vector<int>> mn(LOG, std::vector<int>(n + 1)), mx(LOG, std::vector<int>(n + 1));
    for (long long i = 1; i <= n; ++i) mn[0][i] = mx[0][i] = a[i];
    for (int j = 1; j < LOG; ++j)
        for (long long i = 1; i + (1LL << j) - 1 <= n; ++i) {
            mn[j][i] = std::min(mn[j - 1][i], mn[j - 1][i + (1LL << (j - 1))]);
            mx[j][i] = std::max(mx[j - 1][i], mx[j - 1][i + (1LL << (j - 1))]);
        }
    auto lg = [](long long len) { int r = 0; while ((2LL << r) <= len) ++r; return r; };

    const long long LIMIT = 2200000;
    Reader out(argv[2]);
    long long cntE;
    if (!out.readLL(cntE)) fail("cannot read cnt_E");
    if (cntE < n || cntE > LIMIT) fail("cnt_E = " + std::to_string(cntE) + " is outside [n, 2.2e6]");

    std::vector<int> fmin(cntE + 1), gmax(cntE + 1), sz(cntE + 1);
    std::vector<uint64_t> h1(cntE + 1), h2(cntE + 1);
    for (long long i = 1; i <= n; ++i) {
        fmin[i] = gmax[i] = a[i]; sz[i] = 1; h1[i] = k1[a[i]]; h2[i] = k2[a[i]];
    }
    for (long long c = n + 1; c <= cntE; ++c) {
        long long u, v;
        if (!out.readLL(u) || !out.readLL(v)) fail("cannot read merge operation creating set " + std::to_string(c));
        if (u < 1 || u >= c || v < 1 || v >= c)
            fail("merge creating set " + std::to_string(c) + " references a set id out of range");
        if (!(gmax[u] < fmin[v]))
            fail("merge creating set " + std::to_string(c) + " violates g(S_u) < f(S_v)");
        fmin[c] = fmin[u]; gmax[c] = gmax[v]; sz[c] = sz[u] + sz[v];
        h1[c] = h1[u] + h1[v]; h2[c] = h2[u] + h2[v];
    }
    for (long long i = 0; i < q; ++i) {
        long long k;
        if (!out.readLL(k)) fail("cannot read k_" + std::to_string(i + 1));
        if (k < 1 || k > cntE) fail("k_" + std::to_string(i + 1) + " out of range");
        int l = ql[i], r = qr[i];
        int j = lg(r - l + 1);
        int wantMin = std::min(mn[j][l], mn[j][r - (1 << j) + 1]);
        int wantMax = std::max(mx[j][l], mx[j][r - (1 << j) + 1]);
        if (sz[k] != r - l + 1 || fmin[k] != wantMin || gmax[k] != wantMax ||
            h1[k] != P1[r] - P1[l - 1] || h2[k] != P2[r] - P2[l - 1])
            fail("set " + std::to_string(k) + " is not the required set for requirement " + std::to_string(i + 1));
    }

    double c = (double)cntE;
    double Plow = 100.0 * (1.0 - c / 2200000.0);
    double pts = (cntE == 0) ? 100.0 : bandScore(Plow, 880000.0 / c);
    finish(pts, "OK cnt_E=" + std::to_string(cntE));
}
