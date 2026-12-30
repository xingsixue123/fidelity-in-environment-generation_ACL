// Checker for problem 225 (Set Merging).
// usage: check <input> <contestant output> <reference (unused)>
// Every set is represented by (min, max, size, two independent 64-bit additive hashes).
// Merges are only allowed when g(S_u) < f(S_v), so the union is disjoint and all four
// quantities combine exactly (hashes add modulo 2^64).
#include <bits/stdc++.h>
#include "common.h"
using namespace chk;

static uint64_t splitmix(uint64_t& s) {
    uint64_t z = (s += 0x9E3779B97F4A7C15ULL);
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
    return z ^ (z >> 31);
}

static int fast_read_int(FILE* f, bool& ok) {
    int c = fgetc(f);
    while (c != EOF && isspace(c)) c = fgetc(f);
    if (c == EOF) { ok = false; return 0; }
    bool neg = false;
    if (c == '-') { neg = true; c = fgetc(f); }
    long long v = 0;
    bool any = false;
    while (c != EOF && isdigit(c)) { v = v * 10 + (c - '0'); c = fgetc(f); any = true; if (v > 2000000000LL) { ok = false; return 0; } }
    if (!any) { ok = false; return 0; }
    return (int)(neg ? -v : v);
}

int main(int argc, char** argv) {
    if (argc < 3) grader_fail("usage: check <input> <output> [ref]");
    FILE* fi = fopen(argv[1], "r");
    if (!fi) grader_fail("cannot open input");
    bool ok = true;
    int n = fast_read_int(fi, ok), q = fast_read_int(fi, ok);
    if (!ok || n < 1 || q < 1) grader_fail("bad input header");
    std::vector<int> a(n + 1);
    for (int i = 1; i <= n; i++) a[i] = fast_read_int(fi, ok);
    std::vector<int> L(q), R(q);
    for (int i = 0; i < q; i++) { L[i] = fast_read_int(fi, ok); R[i] = fast_read_int(fi, ok); }
    fclose(fi);
    if (!ok) grader_fail("bad input body");
    for (int i = 1; i <= n; i++) if (a[i] < 1 || a[i] > n) grader_fail("bad permutation");
    for (int i = 0; i < q; i++) if (L[i] < 1 || L[i] > R[i] || R[i] > n) grader_fail("bad query");

    // random hash values per element value (fixed seeds: deterministic grading)
    uint64_t s1 = 0x1234567890ABCDEFULL, s2 = 0x0FEDCBA987654321ULL;
    std::vector<uint64_t> h1(n + 1), h2(n + 1);
    for (int v = 1; v <= n; v++) { h1[v] = splitmix(s1); h2[v] = splitmix(s2); }

    const long long CNT_MAX = 2200000;
    Reader r(argv[2]);
    if (!r.opened()) invalid("cannot open contestant output");
    long long cntE = need_int(r, "cnt_E", n, CNT_MAX);

    std::vector<int> mn(cntE + 1), mx(cntE + 1), sz(cntE + 1);
    std::vector<uint64_t> H1(cntE + 1), H2(cntE + 1);
    for (int i = 1; i <= n; i++) {
        mn[i] = mx[i] = a[i];
        sz[i] = 1;
        H1[i] = h1[a[i]];
        H2[i] = h2[a[i]];
    }
    for (long long c = n; c < cntE; c++) {
        // performing operation that creates set c+1; valid ids are 1..c
        long long u = need_int(r, "u", 1, c);
        long long v = need_int(r, "v", 1, c);
        if (!(mx[u] < mn[v]))
            invalid("operation " + std::to_string(c - n + 1) + ": g(S_u) >= f(S_v)");
        long long k = c + 1;
        mn[k] = mn[u];
        mx[k] = mx[v];
        sz[k] = sz[u] + sz[v];
        H1[k] = H1[u] + H1[v];
        H2[k] = H2[u] + H2[v];
    }
    // required sets
    std::vector<uint64_t> P1(n + 1, 0), P2(n + 1, 0);
    std::vector<int> pmin, pmax;  // use sparse tables for range min / max of values
    for (int i = 1; i <= n; i++) { P1[i] = P1[i - 1] + h1[a[i]]; P2[i] = P2[i - 1] + h2[a[i]]; }
    int LOG = 1;
    while ((1 << LOG) <= n) LOG++;
    std::vector<std::vector<int>> smin(LOG, std::vector<int>(n + 1)), smax(LOG, std::vector<int>(n + 1));
    for (int i = 1; i <= n; i++) smin[0][i] = smax[0][i] = a[i];
    for (int j = 1; j < LOG; j++)
        for (int i = 1; i + (1 << j) - 1 <= n; i++) {
            smin[j][i] = std::min(smin[j - 1][i], smin[j - 1][i + (1 << (j - 1))]);
            smax[j][i] = std::max(smax[j - 1][i], smax[j - 1][i + (1 << (j - 1))]);
        }
    for (int i = 0; i < q; i++) {
        long long k = need_int(r, "k_i", 1, cntE);
        int l = L[i], rr = R[i];
        int len = rr - l + 1;
        int j = 31 - __builtin_clz(len);
        int qmin = std::min(smin[j][l], smin[j][rr - (1 << j) + 1]);
        int qmax = std::max(smax[j][l], smax[j][rr - (1 << j) + 1]);
        if (sz[k] != len || mn[k] != qmin || mx[k] != qmax || H1[k] != P1[rr] - P1[l - 1] ||
            H2[k] != P2[rr] - P2[l - 1])
            invalid("requirement " + std::to_string(i + 1) + ": set " + std::to_string(k) +
                    " is not {a_l..a_r}");
    }
    need_eof(r);

    double cnt = (double)cntE;
    double plow = 100.0 * (1.0 - cnt / 2200000.0);
    double pts = (plow <= 60.0) ? std::max(0.0, plow) : log_band(880000.0 / cnt);
    char msg[200];
    snprintf(msg, sizeof msg, "OK: cnt_E=%lld (reference 880000)", cntE);
    finish(pts, msg);
}
