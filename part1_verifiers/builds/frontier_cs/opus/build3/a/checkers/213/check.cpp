// Checker for problem 213 (Sequence Shift).
// usage: check <input> <contestant output> <reference (unused)>
#include "common.h"
#include <algorithm>

int main(int argc, char** argv) {
    if (argc < 3) reject("usage");
    Reader in(argv[1]);
    int n;
    if (!in.readInt(n, 1, 1000000)) reject("bad input");
    std::vector<int> a(n);
    for (int i = 0; i < n; i++)
        if (!in.readInt(a[i], 1, n)) reject("bad input");

    Reader out(argv[2]);
    long long x;
    if (!out.readLL(x)) reject("cannot read x");
    if (x < 1 || x > n) reject("x out of range [1,n]");
    long long m;
    if (!out.readLL(m)) reject("cannot read m");
    const long long LIMIT = 230LL * n;
    if (m < 0 || m > LIMIT) reject("m out of range [0,230n]");
    for (long long i = 0; i < m; i++) {
        long long l, r, d;
        if (!out.readLL(l) || !out.readLL(r) || !out.readLL(d)) reject("cannot read operation");
        if (l < 1 || r > n || l > r) reject("bad interval");
        if (r - l + 1 != x) reject("interval length != x");
        if (d != 0 && d != 1) reject("bad direction");
        int* b = a.data() + (l - 1);
        int* e = a.data() + r;  // one past
        if (d == 0) std::rotate(b, b + 1, e);   // left shift: leftmost goes to rightmost
        else std::rotate(b, e - 1, e);          // right shift: rightmost goes to leftmost
    }
    for (int i = 0; i < n; i++)
        if (a[i] != i + 1) reject("sequence not sorted at the end");

    double T = (double)m;
    if (m == 0) finish(100.0, "ok, T=0");
    double Plow = 60.0 * std::max(0.0, (230.0 * n - T) / (207.0 * n));
    double pts = logBandMin(T, 23.0 * n, Plow);
    char msg[128];
    snprintf(msg, sizeof msg, "ok, n=%d T=%lld", n, m);
    finish(pts, msg);
}
