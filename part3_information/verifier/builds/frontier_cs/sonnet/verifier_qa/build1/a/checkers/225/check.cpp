// Problem 225: build interval sets by merging sets with g(A) < f(B); minimise the total number of sets.
// usage: check <input> <contestant output> <reference (unused)>
// Sets are only ever disjoint unions (g(A)<f(B)), so each set is summarised by (min,max,size,64-bit additive hash).
#include "tok.h"

static uint64_t splitmix(uint64_t& s) {
    uint64_t z = (s += 0x9e3779b97f4a7c15ULL);
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
    return z ^ (z >> 31);
}

int main(int argc, char** argv) {
    install_guard();
    if (argc < 3) grader_failure("usage");
    FILE* fin = fopen(argv[1], "r");
    if (!fin) grader_failure("cannot open input");
    int n, q;
    if (fscanf(fin, "%d %d", &n, &q) != 2) grader_failure("bad input");
    vector<int> a(n + 1);
    for (int i = 1; i <= n; i++) if (fscanf(fin, "%d", &a[i]) != 1) grader_failure("bad input perm");
    vector<int> L(q), R(q);
    for (int i = 0; i < q; i++) if (fscanf(fin, "%d %d", &L[i], &R[i]) != 2) grader_failure("bad input query");
    fclose(fin);

    // two independent 64-bit random weights per value
    uint64_t seed = 0x5eed1234abcdef01ULL ^ ((uint64_t)n << 32) ^ (uint64_t)q;
    vector<uint64_t> h1(n + 1), h2(n + 1);
    for (int v = 1; v <= n; v++) { h1[v] = splitmix(seed); h2[v] = splitmix(seed); }
    vector<uint64_t> p1(n + 1, 0), p2(n + 1, 0);
    for (int i = 1; i <= n; i++) { p1[i] = p1[i - 1] + h1[a[i]]; p2[i] = p2[i - 1] + h2[a[i]]; }

    Reader rd(argv[2]);
    if (!rd.opened()) fail("cannot open output");
    IntIn in(rd);
    long long cntE;
    if (!in.next(cntE)) fail("empty output");
    if (cntE < n || cntE > 2200000) fail("cnt_E out of range [n, 2.2e6]");
    vector<int> mn(cntE + 1), mx(cntE + 1), sz(cntE + 1);
    vector<uint64_t> s1(cntE + 1), s2(cntE + 1);
    for (int i = 1; i <= n; i++) { mn[i] = mx[i] = a[i]; sz[i] = 1; s1[i] = h1[a[i]]; s2[i] = h2[a[i]]; }
    for (long long c = n + 1; c <= cntE; c++) {
        long long u = in.need("u"), v = in.need("v");
        if (u < 1 || v < 1 || u >= c || v >= c) fail("merge " + to_string(c - n) + ": index out of range");
        if (!(mx[u] < mn[v])) fail("merge " + to_string(c - n) + ": g(S_u) < f(S_v) violated");
        mn[c] = mn[u];
        mx[c] = mx[v];
        sz[c] = sz[u] + sz[v];
        s1[c] = s1[u] + s1[v];
        s2[c] = s2[u] + s2[v];
    }
    for (int i = 0; i < q; i++) {
        long long k = in.need("k_i");
        if (k < 1 || k > cntE) fail("k_" + to_string(i + 1) + " out of range");
        int l = L[i], r = R[i];
        if (sz[k] != r - l + 1 || s1[k] != p1[r] - p1[l - 1] || s2[k] != p2[r] - p2[l - 1])
            fail("requirement " + to_string(i + 1) + " not satisfied by S_k");
    }
    if (!rd.only_ws_left()) fail("extra output after the answer");

    double x = (double)cntE;
    double Pl = 100.0 * (1.0 - x / 2200000.0), P;
    if (Pl <= 60.0) P = max(0.0, Pl);
    else P = min(100.0, 60.0 + log(880000.0 / x));
    char buf[100];
    snprintf(buf, sizeof buf, "ok: cnt_E=%lld", cntE);
    finish(P, buf);
}
