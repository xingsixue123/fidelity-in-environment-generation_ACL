// Problem 225: build sets by merging (g(A) < f(B)); the q requested interval sets must exist; score = total set count.
#include "ckcommon.h"
using namespace std;
typedef unsigned long long u64;

static u64 splitmix(u64& s) {
    u64 z = (s += 0x9E3779B97F4A7C15ULL);
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
    return z ^ (z >> 31);
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    Reader in;
    if (!in.open(argv[1])) finish(0, "cannot open input");
    long long n, q;
    if (!in.readInt(n) || !in.readInt(q) || n < 1 || q < 1 || n > 100000 || q > 1000000) finish(0, "bad input");
    vector<int> a(n + 1);
    for (int i = 1; i <= n; i++) { long long t; if (!in.readInt(t) || t < 1 || t > n) finish(0, "bad input"); a[i] = (int)t; }
    vector<int> L(q), R(q);
    for (int i = 0; i < q; i++) {
        long long l, r;
        if (!in.readInt(l) || !in.readInt(r) || l < 1 || r > n || l > r) finish(0, "bad input");
        L[i] = (int)l; R[i] = (int)r;
    }
    // two independent 64-bit additive hashes of a set of values (sets are always disjoint unions)
    u64 seed = 0x1234567ULL * 1000003ULL + 987654321ULL + (u64)n * 7919 + (u64)q;
    vector<u64> h1(n + 1), h2(n + 1);
    for (int v = 1; v <= n; v++) { h1[v] = splitmix(seed); h2[v] = splitmix(seed); }
    vector<u64> p1(n + 1, 0), p2(n + 1, 0);
    for (int i = 1; i <= n; i++) { p1[i] = p1[i - 1] + h1[a[i]]; p2[i] = p2[i - 1] + h2[a[i]]; }

    const long long LIM = 2200000;
    Reader out;
    if (!out.open(argv[2], 96ULL << 20)) finish(0, "cannot open output");
    long long cntE;
    if (!out.readInt(cntE)) finish(0, "missing cnt_E");
    if (cntE < n || cntE > LIM) finish(0, "cnt_E out of range");
    vector<int> f(cntE + 1), g(cntE + 1);
    vector<u64> H1(cntE + 1), H2(cntE + 1);
    for (int i = 1; i <= n; i++) { f[i] = g[i] = a[i]; H1[i] = h1[a[i]]; H2[i] = h2[a[i]]; }
    for (long long c = n + 1; c <= cntE; c++) {
        long long u, v;
        if (!out.readInt(u) || !out.readInt(v)) finish(0, "missing merge operation");
        if (u < 1 || v < 1 || u >= c || v >= c) finish(0, "merge operand out of range");
        if (!(g[u] < f[v])) finish(0, "merge condition g(S_u) < f(S_v) violated");
        f[c] = f[u]; g[c] = g[v];
        H1[c] = H1[u] + H1[v]; H2[c] = H2[u] + H2[v];
    }
    for (int i = 0; i < q; i++) {
        long long k;
        if (!out.readInt(k)) finish(0, "missing answer index");
        if (k < 1 || k > cntE) finish(0, "answer index out of range");
        u64 e1 = p1[R[i]] - p1[L[i] - 1], e2 = p2[R[i]] - p2[L[i] - 1];
        if (H1[k] != e1 || H2[k] != e2) finish(0, "a required set does not match");
    }
    double X = (double)cntE;
    double P_low = 100.0 * (1.0 - X / 2200000.0);
    double P = logBand(P_low, 880000.0 / X);
    char b[128]; snprintf(b, sizeof b, "ok: cnt_E=%lld", cntE);
    finish(P, b);
}
