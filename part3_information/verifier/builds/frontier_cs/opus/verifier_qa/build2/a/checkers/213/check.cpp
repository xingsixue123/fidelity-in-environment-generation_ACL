// Checker for problem 213 (sorting with cyclic shifts of a fixed-length segment).
// Usage: check <input> <output> <ref>
#include "tokreader.h"
#include <vector>
#include <algorithm>
#include <cstring>

static void fail(const char* why) { printf("INVALID: %s\n", why); emitPoints(0); exit(0); }

int main(int argc, char** argv) {
    if (argc < 3) { emitPoints(0); return 0; }
    TokReader in(argv[1]);
    long long n;
    if (!in.ok || !in.readInt(n) || n < 1) { printf("bad input\n"); emitPoints(0); return 1; }
    std::vector<int> a(n + 1);
    for (long long i = 1; i <= n; i++) { long long v; in.readInt(v); a[i] = (int)v; }
    TokReader out(argv[2]);
    if (!out.ok) fail("cannot open output");
    long long x, m;
    if (!out.readInt(x)) fail("cannot read x");
    if (x < 1 || x > n) fail("x out of range [1,n]");
    if (!out.readInt(m)) fail("cannot read m");
    if (m < 0 || m > 230 * n) fail("m out of range [0,230n]");
    for (long long i = 0; i < m; i++) {
        long long l, r, d;
        if (!out.readInt(l) || !out.readInt(r) || !out.readInt(d)) fail("cannot read operation");
        if (l < 1 || r > n || l > r || r - l + 1 != x) fail("invalid segment (need r-l+1=x, 1<=l<=r<=n)");
        if (d != 0 && d != 1) fail("invalid direction");
        if (l == r) continue;
        if (d == 0) {   // left: leftmost element moves to the rightmost position
            int t = a[l];
            memmove(&a[l], &a[l + 1], sizeof(int) * (size_t)(r - l));
            a[r] = t;
        } else {        // right: rightmost element moves to the leftmost position
            int t = a[r];
            memmove(&a[l + 1], &a[l], sizeof(int) * (size_t)(r - l));
            a[l] = t;
        }
    }
    if (!out.atEndOnlyWs()) fail("extra output after answer");
    for (long long i = 1; i <= n; i++) if (a[i] != i) fail("sequence is not sorted at the end");
    double T = (double)m, ref = 23.0 * n;
    double Pl = 60.0 * std::max(0.0, (230.0 * n - T) / (207.0 * n));
    double P = scoreMinimize(T, ref, Pl);
    printf("n=%lld x=%lld T=%lld points=%.6f\n", n, x, m, P);
    emitPoints(P);
    return 0;
}
