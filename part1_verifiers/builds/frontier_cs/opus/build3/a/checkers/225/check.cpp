// Checker for problem 225 (Set Merging).
// usage: check <input> <contestant output> <reference (unused)>
//
// Sets are represented by (min, max, size, H1, H2) where H1/H2 are sums of
// random 64-bit keys of the elements.  A merge requires g(S_u) < f(S_v), so the
// two sets are disjoint and the union's hash is exactly the sum of the hashes.
// A requirement {a_l..a_r} is matched by size and both hashes (collision
// probability ~2^-128 per comparison).
#include "common.h"
#include <algorithm>

static uint64_t sm_state;
static uint64_t splitmix() {
    uint64_t z = (sm_state += 0x9E3779B97F4A7C15ULL);
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
    return z ^ (z >> 31);
}

int main(int argc, char** argv) {
    if (argc < 3) reject("usage");
    Reader in(argv[1]);
    int n, q;
    if (!in.readInt(n, 1, 1 << 20) || !in.readInt(q, 1, 1 << 22)) reject("bad input");
    std::vector<int> a(n + 1);
    for (int i = 1; i <= n; i++)
        if (!in.readInt(a[i], 1, n)) reject("bad input");
    std::vector<int> ql(q), qr(q);
    for (int i = 0; i < q; i++)
        if (!in.readInt(ql[i], 1, n) || !in.readInt(qr[i], ql[i], n)) reject("bad input");

    sm_state = 0x5EED1375ABCDEF01ULL;
    std::vector<uint64_t> k1(n + 1), k2(n + 1);
    for (int v = 1; v <= n; v++) { k1[v] = splitmix(); k2[v] = splitmix(); }
    std::vector<uint64_t> p1(n + 1, 0), p2(n + 1, 0);
    for (int i = 1; i <= n; i++) { p1[i] = p1[i - 1] + k1[a[i]]; p2[i] = p2[i - 1] + k2[a[i]]; }

    const long long MAXCNT = 2200000;
    Reader out(argv[2]);
    long long cntE;
    if (!out.readLL(cntE)) reject("cannot read cnt_E");
    if (cntE < n || cntE > MAXCNT) reject("cnt_E not in [n, 2.2e6]");
    const int C = (int)cntE;
    std::vector<int> f(C + 1), g(C + 1), sz(C + 1);
    std::vector<uint64_t> h1(C + 1), h2(C + 1);
    for (int i = 1; i <= n; i++) {
        f[i] = g[i] = a[i];
        sz[i] = 1;
        h1[i] = k1[a[i]];
        h2[i] = k2[a[i]];
    }
    for (int cnt = n; cnt < C; cnt++) {
        long long u, v;
        if (!out.readLL(u) || !out.readLL(v)) reject("cannot read merge operation");
        if (u < 1 || u > cnt || v < 1 || v > cnt) reject("merge operand out of range");
        if (!(g[u] < f[v])) reject("merge requires g(S_u) < f(S_v)");
        int id = cnt + 1;
        f[id] = f[u];
        g[id] = g[v];
        sz[id] = sz[u] + sz[v];
        h1[id] = h1[u] + h1[v];
        h2[id] = h2[u] + h2[v];
    }
    for (int i = 0; i < q; i++) {
        long long k;
        if (!out.readLL(k)) reject("cannot read answer k_i");
        if (k < 1 || k > C) reject("k_i out of range");
        int l = ql[i], r = qr[i];
        if (sz[k] != r - l + 1 || h1[k] != p1[r] - p1[l - 1] || h2[k] != p2[r] - p2[l - 1])
            reject("S_{k_i} is not the required set");
    }
    double x = (double)C;
    double Plow = 100.0 * (1.0 - x / 2200000.0);
    double pts = logBandMin(x, 880000.0, Plow);
    char msg[128];
    snprintf(msg, sizeof msg, "ok, cnt_E=%d", C);
    finish(pts, msg);
}
