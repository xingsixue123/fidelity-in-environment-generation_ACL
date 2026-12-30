// Checker for problem 225 (set merging). Usage: check <input> <output> <ref>
// Exact verification: every constructed set is a disjoint union (g(A) < f(B)), so it is fully
// described for our purposes by (size, min value, max value, min position, max position), where the
// position of a value is its index in the permutation. A set S equals {a_u : l<=u<=r} iff
// |S| = r-l+1 and every element's position lies in [l,r] (minPos >= l, maxPos <= r).
#include "tokreader.h"
#include <vector>
#include <algorithm>

static void fail(const char* why) { printf("INVALID: %s\n", why); emitPoints(0); exit(0); }

int main(int argc, char** argv) {
    if (argc < 3) { emitPoints(0); return 0; }
    TokReader in(argv[1]);
    long long n, q;
    if (!in.ok || !in.readInt(n) || !in.readInt(q) || n < 1 || q < 0) { printf("bad input\n"); emitPoints(0); return 1; }
    std::vector<int> pos(n + 1, 0);
    for (long long i = 1; i <= n; i++) { long long v; in.readInt(v); if (v < 1 || v > n) { printf("bad input\n"); emitPoints(0); return 1; } pos[v] = (int)i; }
    std::vector<int> ql(q), qr(q);
    for (long long i = 0; i < q; i++) { long long l, r; in.readInt(l); in.readInt(r); ql[i] = (int)l; qr[i] = (int)r; }

    const long long LIMIT = 2200000;
    TokReader out(argv[2]);
    if (!out.ok) fail("cannot open output");
    long long cntE;
    if (!out.readInt(cntE)) fail("cannot read cnt_E");
    if (cntE < n || cntE > LIMIT) fail("cnt_E out of range [n, 2.2e6]");
    std::vector<int> sz(cntE + 1), mnV(cntE + 1), mxV(cntE + 1), mnP(cntE + 1), mxP(cntE + 1);
    // initial singletons S_i = {a_i}: value a_i at position i
    {
        // recover a_i from pos[]
        for (long long v = 1; v <= n; v++) {
            int i = pos[v];
            sz[i] = 1; mnV[i] = mxV[i] = (int)v; mnP[i] = mxP[i] = i;
        }
    }
    for (long long c = n + 1; c <= cntE; c++) {
        long long u, v;
        if (!out.readInt(u) || !out.readInt(v)) fail("cannot read merge operation");
        if (u < 1 || u >= c || v < 1 || v >= c) fail("merge operand out of range");
        if (!(mxV[u] < mnV[v])) fail("merge condition g(S_u) < f(S_v) violated");
        sz[c] = sz[u] + sz[v];
        mnV[c] = mnV[u]; mxV[c] = mxV[v];
        mnP[c] = std::min(mnP[u], mnP[v]); mxP[c] = std::max(mxP[u], mxP[v]);
    }
    for (long long i = 0; i < q; i++) {
        long long k;
        if (!out.readInt(k)) fail("cannot read k_i");
        if (k < 1 || k > cntE) fail("k_i out of range");
        int l = ql[i], r = qr[i];
        if (sz[k] != r - l + 1 || mnP[k] < l || mxP[k] > r) fail("some required set is not matched by S_{k_i}");
    }
    if (!out.atEndOnlyWs()) fail("extra output after answer");
    double x = (double)cntE;
    double Pl = 100.0 * (1.0 - x / (double)LIMIT);
    double P = scoreMinimize(x, 880000.0, Pl);
    printf("n=%lld q=%lld cnt_E=%lld points=%.6f\n", n, q, cntE, P);
    emitPoints(P);
    return 0;
}
