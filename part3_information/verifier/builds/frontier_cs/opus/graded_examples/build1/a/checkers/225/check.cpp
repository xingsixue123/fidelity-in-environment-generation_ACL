// Checker for problem 225 (set merging, g(S_u) < f(S_v)).
// Sets are represented by (min, max, size, two 64-bit additive hashes of random per-value weights).
// Merged sets are always disjoint (g(A) < f(B)), so additive hashing is an exact multiset digest
// up to a ~2^-128 collision chance.
#include "common.h"
#include <cstdint>
using namespace chk;

static uint64_t splitmix(uint64_t &s) {
    uint64_t z = (s += 0x9E3779B97F4A7C15ULL);
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
    return z ^ (z >> 31);
}

int main(int argc, char **argv) {
    if (argc < 3) finish(0, "usage: check <in> <out> [ref]");
    Reader in, out;
    if (!in.open(argv[1])) finish(0, "cannot open input");
    if (!out.open(argv[2])) fail("cannot open contestant output");
    long long n = readInt(in, 1, 1 << 20, "n");
    long long q = readInt(in, 1, 1 << 22, "q");
    std::vector<int> a(n + 1);
    for (long long i = 1; i <= n; i++) a[i] = (int)readInt(in, 1, n, "a_i");
    std::vector<int> ql(q), qr(q);
    for (long long i = 0; i < q; i++) {
        ql[i] = (int)readInt(in, 1, n, "l_i");
        qr[i] = (int)readInt(in, ql[i], n, "r_i");
    }

    uint64_t seed = 0x5EED1234ABCDULL ^ (uint64_t)n * 1000003ULL ^ (uint64_t)q;
    std::vector<uint64_t> w1(n + 1), w2(n + 1);
    for (long long v = 1; v <= n; v++) { w1[v] = splitmix(seed); w2[v] = splitmix(seed); }
    // prefix hashes over positions
    std::vector<uint64_t> p1(n + 1, 0), p2(n + 1, 0);
    for (long long i = 1; i <= n; i++) { p1[i] = p1[i - 1] + w1[a[i]]; p2[i] = p2[i - 1] + w2[a[i]]; }

    const long long LIMIT = 2200000;
    long long cnt = readInt(out, n, LIMIT, "cnt_E (n..2.2e6)");
    std::vector<int> mn(cnt + 1), mx(cnt + 1), sz(cnt + 1);
    std::vector<uint64_t> h1(cnt + 1), h2(cnt + 1);
    for (long long i = 1; i <= n; i++) {
        mn[i] = mx[i] = a[i]; sz[i] = 1; h1[i] = w1[a[i]]; h2[i] = w2[a[i]];
    }
    for (long long c = n + 1; c <= cnt; c++) {
        long long u = readInt(out, 1, c - 1, "u (1..cnt')");
        long long v = readInt(out, 1, c - 1, "v (1..cnt')");
        if (!(mx[u] < mn[v]))
            fail("operation creating set " + std::to_string(c) + ": g(S_u) < f(S_v) violated");
        mn[c] = mn[u]; mx[c] = mx[v]; sz[c] = sz[u] + sz[v];
        h1[c] = h1[u] + h1[v]; h2[c] = h2[u] + h2[v];
    }
    for (long long i = 0; i < q; i++) {
        long long k = readInt(out, 1, cnt, "k_i (1..cnt_E)");
        int l = ql[i], r = qr[i];
        if (sz[k] != r - l + 1 || h1[k] != p1[r] - p1[l - 1] || h2[k] != p2[r] - p2[l - 1])
            fail("requirement " + std::to_string(i + 1) + ": set S_k does not match the required set");
    }

    double c = (double)cnt;
    double Plow = 100.0 * (1.0 - c / 2200000.0);
    double P;
    if (cnt == 0) P = 100;
    else if (Plow <= 60) P = std::max(0.0, Plow);
    else P = std::min(100.0, 60 + std::log(880000.0 / c));
    finish(P, "OK cnt_E=" + std::to_string(cnt));
}
