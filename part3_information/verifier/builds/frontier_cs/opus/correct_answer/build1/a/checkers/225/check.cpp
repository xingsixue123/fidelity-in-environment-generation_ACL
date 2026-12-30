// Checker for problem 225 (set merging, CF-style "obtain all required interval-value sets").
#include "ckio.h"
#include <vector>
#include <algorithm>
#include <cstdint>

static uint64_t splitmix(uint64_t& s) {
    uint64_t z = (s += 0x9E3779B97F4A7C15ULL);
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
    return z ^ (z >> 31);
}

int main(int argc, char** argv) {
    if (argc < 3) fail("usage: check in out [ref]");
    Reader in(argv[1]);
    long long n, q;
    if (!in.read_int(n, 1, 1 << 20) || !in.read_int(q, 1, 1 << 24)) fail("bad input file");
    std::vector<int> a(n + 1);
    for (long long i = 1; i <= n; i++) {
        long long v;
        if (!in.read_int(v, 1, n)) fail("bad input file");
        a[i] = (int)v;
    }
    std::vector<int> ql(q), qr(q);
    for (long long i = 0; i < q; i++) {
        long long l, r;
        if (!in.read_int(l, 1, n) || !in.read_int(r, l, n)) fail("bad input file");
        ql[i] = (int)l;
        qr[i] = (int)r;
    }
    // Two independent random weights per value; a set is fingerprinted by (size, min, max, sum w1, sum w2).
    // Merged sets are always disjoint (max(S_u) < min(S_v)), so sums are exact set fingerprints up to
    // hash collisions (probability ~2^-128 per comparison).
    uint64_t seed = 0x5EED225ULL;
    std::vector<uint64_t> w1(n + 1), w2(n + 1);
    for (long long v = 1; v <= n; v++) { w1[v] = splitmix(seed); w2[v] = splitmix(seed); }
    std::vector<uint64_t> P1(n + 1, 0), P2(n + 1, 0);
    for (long long i = 1; i <= n; i++) { P1[i] = P1[i - 1] + w1[a[i]]; P2[i] = P2[i - 1] + w2[a[i]]; }
    // sparse tables for range min / max of a[]
    int LOG = 1;
    while ((1LL << LOG) <= n) LOG++;
    std::vector<std::vector<int>> mn(LOG, std::vector<int>(n + 1)), mx(LOG, std::vector<int>(n + 1));
    for (int i = 1; i <= n; i++) mn[0][i] = mx[0][i] = a[i];
    for (int j = 1; j < LOG; j++)
        for (int i = 1; i + (1 << j) - 1 <= n; i++) {
            mn[j][i] = std::min(mn[j - 1][i], mn[j - 1][i + (1 << (j - 1))]);
            mx[j][i] = std::max(mx[j - 1][i], mx[j - 1][i + (1 << (j - 1))]);
        }

    const long long CAP = 2200000;
    Reader out(argv[2]);
    if (!out.ok()) fail("cannot open output");
    long long cnt;
    if (!out.read_int(cnt, n, CAP)) fail("first token must be cnt_E in [n, 2.2e6]");
    std::vector<int> smin(cnt + 1), smax(cnt + 1), ssz(cnt + 1);
    std::vector<uint64_t> h1(cnt + 1), h2(cnt + 1);
    for (long long i = 1; i <= n; i++) {
        smin[i] = smax[i] = a[i];
        ssz[i] = 1;
        h1[i] = w1[a[i]];
        h2[i] = w2[a[i]];
    }
    for (long long c = n + 1; c <= cnt; c++) {
        long long u, v;
        if (!out.read_int(u, 1, c - 1) || !out.read_int(v, 1, c - 1))
            fail("operation %lld: need two integers u v in [1, %lld]", c - n, c - 1);
        if (!(smax[u] < smin[v])) fail("operation %lld: g(S_u) < f(S_v) violated (u=%lld v=%lld)", c - n, u, v);
        smin[c] = smin[u];
        smax[c] = smax[v];
        ssz[c] = ssz[u] + ssz[v];
        h1[c] = h1[u] + h1[v];
        h2[c] = h2[u] + h2[v];
    }
    for (long long i = 0; i < q; i++) {
        long long k;
        if (!out.read_int(k, 1, cnt)) fail("answer %lld: need an integer set id in [1, cnt_E]", i + 1);
        int l = ql[i], r = qr[i];
        int j = 31 - __builtin_clz(r - l + 1);
        int qmn = std::min(mn[j][l], mn[j][r - (1 << j) + 1]);
        int qmx = std::max(mx[j][l], mx[j][r - (1 << j) + 1]);
        if (ssz[k] != r - l + 1 || smin[k] != qmn || smax[k] != qmx || h1[k] != P1[r] - P1[l - 1] ||
            h2[k] != P2[r] - P2[l - 1])
            fail("answer %lld: set %lld is not {a_u : %d <= u <= %d}", i + 1, k, l, r);
    }
    if (!out.at_eof()) fail("extra data after the q answers");
    double x = (double)cnt;
    double low = 100.0 * (1.0 - x / 2200000.0);
    double pts = log_band(low, 880000.0 / x);
    note("OK cnt_E=%lld reference=880000", cnt);
    finish(pts);
}
