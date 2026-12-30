// Checker for problem 225 (set merging, CF-style "g(A) < f(B)" merges).
// Each set is represented by (min, max, size, two 64-bit random-weight sums). Merges only ever join
// disjoint sets (g(A) < f(B)), so a set equals the target range set iff size/min/max agree and the
// 128-bit random fingerprint matches (false-accept probability ~2^-128 per query).
#include <bits/stdc++.h>
#include "common.h"
using namespace std;

static const long long LIMIT = 2200000;

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <in> <out> [ref]");
    Reader in, out;
    if (!in.open(argv[1])) finish(0, "cannot open input");
    if (!out.open(argv[2])) reject("cannot open output");
    string t;
    long long n, q;
    if (!in.token(t) || !parse_ll(t, n) || n < 1 || n > 100000) finish(0, "bad input n");
    if (!in.token(t) || !parse_ll(t, q) || q < 1 || q > 10000000) finish(0, "bad input q");
    vector<int> a(n + 1);
    for (int i = 1; i <= n; i++) { long long v = 0; in.token(t); parse_ll(t, v); a[i] = (int)v; }
    vector<int> ql(q), qr(q);
    for (long long i = 0; i < q; i++) {
        long long l = 0, r = 0; in.token(t); parse_ll(t, l); in.token(t); parse_ll(t, r);
        ql[i] = (int)l; qr[i] = (int)r;
    }

    // random weights per value (deterministic seed)
    mt19937_64 rng(0x9E3779B97F4A7C15ULL ^ (uint64_t)n * 1000003ULL ^ (uint64_t)q);
    vector<uint64_t> w1(n + 1), w2(n + 1);
    for (int v = 1; v <= n; v++) { w1[v] = rng(); w2[v] = rng(); }
    // prefix fingerprints over positions, sparse tables for min/max over positions
    vector<uint64_t> p1(n + 1, 0), p2(n + 1, 0);
    for (int i = 1; i <= n; i++) { p1[i] = p1[i - 1] + w1[a[i]]; p2[i] = p2[i - 1] + w2[a[i]]; }
    int LOG = 1; while ((1 << LOG) <= n) LOG++;
    vector<vector<int>> mn(LOG, vector<int>(n + 1)), mx(LOG, vector<int>(n + 1));
    for (int i = 1; i <= n; i++) mn[0][i] = mx[0][i] = a[i];
    for (int k = 1; k < LOG; k++)
        for (int i = 1; i + (1 << k) - 1 <= n; i++) {
            mn[k][i] = min(mn[k - 1][i], mn[k - 1][i + (1 << (k - 1))]);
            mx[k][i] = max(mx[k - 1][i], mx[k - 1][i + (1 << (k - 1))]);
        }
    auto rmin = [&](int l, int r) { int k = 31 - __builtin_clz(r - l + 1); return min(mn[k][l], mn[k][r - (1 << k) + 1]); };
    auto rmax = [&](int l, int r) { int k = 31 - __builtin_clz(r - l + 1); return max(mx[k][l], mx[k][r - (1 << k) + 1]); };

    long long cntE = read_int(out, n, LIMIT, "cnt_E");
    vector<int> smin(cntE + 1), smax(cntE + 1), ssz(cntE + 1);
    vector<uint64_t> h1(cntE + 1), h2(cntE + 1);
    for (int i = 1; i <= n; i++) { smin[i] = smax[i] = a[i]; ssz[i] = 1; h1[i] = w1[a[i]]; h2[i] = w2[a[i]]; }
    for (long long c = n + 1; c <= cntE; c++) {
        long long u = read_int(out, 1, c - 1, "merge operand u");
        long long v = read_int(out, 1, c - 1, "merge operand v");
        if (!(smax[u] < smin[v]))
            reject("merge #" + to_string(c - n) + " violates g(S_u) < f(S_v)");
        smin[c] = smin[u]; smax[c] = smax[v]; ssz[c] = ssz[u] + ssz[v];
        h1[c] = h1[u] + h1[v]; h2[c] = h2[u] + h2[v];
    }
    for (long long i = 0; i < q; i++) {
        long long k = read_int(out, 1, cntE, "k_i");
        int l = ql[i], r = qr[i];
        bool ok = ssz[k] == r - l + 1 && smin[k] == rmin(l, r) && smax[k] == rmax(l, r)
               && h1[k] == p1[r] - p1[l - 1] && h2[k] == p2[r] - p2[l - 1];
        if (!ok) reject("requirement " + to_string(i + 1) + ": set " + to_string(k) + " does not equal the required set");
    }
    double low = 100.0 * (1.0 - cntE / (double)LIMIT);
    double P = band_points(low, 880000.0 / (double)cntE);
    char buf[128];
    snprintf(buf, sizeof buf, "OK cnt_E=%lld", cntE);
    finish(P, buf);
}
