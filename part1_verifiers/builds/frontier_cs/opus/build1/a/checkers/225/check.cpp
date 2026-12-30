// Checker for problem 225 (set merging with g(A) < f(B)).
// usage: check <input> <output> <ref>
// Sets are tracked by (min, max, size, two independent 64-bit random-sum hashes).
// Because merged sets are value-disjoint (g(A) < f(B)), union = concatenation and
// all five attributes combine exactly; required sets are compared against prefix sums.
#include "ckcommon.h"
#include <algorithm>
#include <cstdint>
using namespace ck;

static inline uint64_t splitmix(uint64_t& s) {
    uint64_t z = (s += 0x9E3779B97F4A7C15ULL);
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
    return z ^ (z >> 31);
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check in out [ref]");
    Reader In(argv[1]);
    long long n, q;
    if (!read_ll(In, n) || !read_ll(In, q) || n < 1 || q < 0) finish(0, "bad input");
    std::vector<int> a(n + 1);
    for (int i = 1; i <= n; i++) { long long v; if (!read_ll(In, v)) finish(0, "bad input"); a[i] = (int)v; }
    std::vector<int> ql(q), qr(q);
    for (long long i = 0; i < q; i++) {
        long long l, r;
        if (!read_ll(In, l) || !read_ll(In, r)) finish(0, "bad input");
        ql[i] = (int)l; qr[i] = (int)r;
    }

    const long long LIMIT = 2200000;
    std::vector<uint64_t> hv1(n + 1), hv2(n + 1);
    uint64_t seed = 0x2251A2B3C4D5E6F7ULL;
    for (int v = 1; v <= n; v++) { hv1[v] = splitmix(seed); hv2[v] = splitmix(seed); }
    // prefix sums over positions
    std::vector<uint64_t> p1(n + 1, 0), p2(n + 1, 0);
    for (int i = 1; i <= n; i++) { p1[i] = p1[i - 1] + hv1[a[i]]; p2[i] = p2[i - 1] + hv2[a[i]]; }

    Reader R(argv[2]);
    long long cntE;
    if (!read_ll(R, cntE)) reject("cannot read cnt_E");
    if (cntE < n || cntE > LIMIT) reject("cnt_E out of range [n, 2.2e6]");
    std::vector<int> mn(cntE + 1), mx(cntE + 1), sz(cntE + 1);
    std::vector<uint64_t> h1(cntE + 1), h2(cntE + 1);
    for (int i = 1; i <= n; i++) { mn[i] = mx[i] = a[i]; sz[i] = 1; h1[i] = hv1[a[i]]; h2[i] = hv2[a[i]]; }
    for (long long c = n + 1; c <= cntE; c++) {
        long long u, v;
        if (!read_ll(R, u) || !read_ll(R, v)) reject("cannot read merge operation " + std::to_string(c - n));
        if (u < 1 || v < 1 || u >= c || v >= c) reject("merge operation " + std::to_string(c - n) + " references a non-existing set");
        if (!(mx[u] < mn[v])) reject("merge operation " + std::to_string(c - n) + " violates g(S_u) < f(S_v)");
        mn[c] = mn[u]; mx[c] = mx[v]; sz[c] = sz[u] + sz[v];
        h1[c] = h1[u] + h1[v]; h2[c] = h2[u] + h2[v];
    }
    // min / max over position ranges via sparse tables
    int LOG = 1; while ((1 << LOG) <= n) LOG++;
    std::vector<std::vector<int>> smn(LOG, std::vector<int>(n + 1)), smx(LOG, std::vector<int>(n + 1));
    for (int i = 1; i <= n; i++) smn[0][i] = smx[0][i] = a[i];
    for (int k = 1; k < LOG; k++)
        for (int i = 1; i + (1 << k) - 1 <= n; i++) {
            smn[k][i] = std::min(smn[k - 1][i], smn[k - 1][i + (1 << (k - 1))]);
            smx[k][i] = std::max(smx[k - 1][i], smx[k - 1][i + (1 << (k - 1))]);
        }
    for (long long i = 0; i < q; i++) {
        long long k;
        if (!read_ll(R, k)) reject("cannot read k_" + std::to_string(i + 1));
        if (k < 1 || k > cntE) reject("k_" + std::to_string(i + 1) + " out of range");
        int l = ql[i], r = qr[i];
        int lg = 31 - __builtin_clz(r - l + 1);
        int qmn = std::min(smn[lg][l], smn[lg][r - (1 << lg) + 1]);
        int qmx = std::max(smx[lg][l], smx[lg][r - (1 << lg) + 1]);
        if (sz[k] != r - l + 1 || mn[k] != qmn || mx[k] != qmx ||
            h1[k] != p1[r] - p1[l - 1] || h2[k] != p2[r] - p2[l - 1])
            reject("set S_k for requirement " + std::to_string(i + 1) + " is not the required set");
    }

    double c = (double)cntE;
    double Plow = 100.0 * (1.0 - c / 2200000.0);
    double P = (cntE == 0) ? 100.0 : log_band_min(Plow, 880000.0, c);
    printf("cnt_E=%lld reference=880000\n", cntE);
    finish(P);
}
