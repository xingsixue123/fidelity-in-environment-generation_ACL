// Checker for problem 213 (sorting with cyclic shifts of a fixed-length window).
#include "ckio.h"
#include <vector>
#include <algorithm>

int main(int argc, char** argv) {
    if (argc < 3) fail("usage: check in out [ref]");
    Reader in(argv[1]);
    long long n;
    if (!in.read_int(n, 1, 1000000)) fail("bad input file");
    std::vector<int> a(n);
    for (long long i = 0; i < n; i++) {
        long long v;
        if (!in.read_int(v, 1, n)) fail("bad input file");
        a[i] = (int)v;
    }
    Reader out(argv[2]);
    if (!out.ok()) fail("cannot open output");
    long long x, m;
    if (!out.read_int(x, 1, n)) fail("first token must be the window length x in [1, n]");
    long long lim = 230 * n;
    if (!out.read_int(m, 0, lim)) fail("second token must be the operation count m in [0, 230n=%lld]", lim);
    int* p = a.data();
    for (long long k = 0; k < m; k++) {
        long long l, r, d;
        if (!out.read_int(l, 1, n) || !out.read_int(r, 1, n) || !out.read_int(d, 0, 1))
            fail("operation %lld: missing or malformed 'l r d'", k + 1);
        if (r - l + 1 != x) fail("operation %lld: r-l+1 != x (l=%lld r=%lld x=%lld)", k + 1, l, r, x);
        int L = (int)l - 1, R = (int)r - 1;
        if (L == R) continue;
        if (d == 0) {  // left shift: leftmost element moves to the rightmost position
            int t = p[L];
            memmove(p + L, p + L + 1, sizeof(int) * (R - L));
            p[R] = t;
        } else {  // right shift: rightmost element moves to the leftmost position
            int t = p[R];
            memmove(p + L + 1, p + L, sizeof(int) * (R - L));
            p[L] = t;
        }
    }
    if (!out.at_eof()) fail("extra data after %lld operations", m);
    for (long long i = 0; i < n; i++)
        if (a[i] != i + 1) fail("sequence is not sorted after all operations (position %lld holds %d)", i + 1, a[i]);
    if (m == 0) {
        note("OK T=0");
        finish(100.0);
    }
    double T = (double)m, N = (double)n;
    double low = 60.0 * std::max(0.0, (230.0 * N - T) / (207.0 * N));
    double pts = log_band(low, 23.0 * N / T);
    note("OK T=%lld reference=%.0f", m, 23.0 * N);
    finish(pts);
}
