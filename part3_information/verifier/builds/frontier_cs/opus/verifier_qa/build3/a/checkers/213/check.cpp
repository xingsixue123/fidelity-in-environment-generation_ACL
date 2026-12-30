// Checker for problem 213 (Sequence Shift / moqueve).
// usage: check <input> <contestant output> <reference (unused)>
#include <bits/stdc++.h>
#include "common.h"
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 3) grader_fail("usage: check <input> <output> [ref]");
    // ---- input
    FILE* fi = fopen(argv[1], "r");
    if (!fi) grader_fail("cannot open input");
    int n;
    if (fscanf(fi, "%d", &n) != 1 || n < 1 || n > 1000000) grader_fail("bad input header");
    std::vector<int> a(n + 1);
    for (int i = 1; i <= n; i++)
        if (fscanf(fi, "%d", &a[i]) != 1) grader_fail("bad input permutation");
    fclose(fi);

    // ---- output
    Reader r(argv[2]);
    if (!r.opened()) invalid("cannot open contestant output");
    long long x = need_int(r, "x", 1, n);
    long long m = need_int(r, "m", 0, 230LL * n);
    for (long long i = 0; i < m; i++) {
        long long l = need_int(r, "l", 1, n);
        long long rr = need_int(r, "r", 1, n);
        long long d = need_int(r, "d", 0, 1);
        if (rr < l) invalid("operation " + std::to_string(i + 1) + ": r < l");
        if (rr - l + 1 != x) invalid("operation " + std::to_string(i + 1) + ": r-l+1 != x");
        if (x == 1) continue;
        int* seg = a.data() + l;
        if (d == 0) {  // left shift: leftmost element goes to the rightmost position
            int t = seg[0];
            memmove(seg, seg + 1, sizeof(int) * (x - 1));
            seg[x - 1] = t;
        } else {  // right shift: rightmost element goes to the leftmost position
            int t = seg[x - 1];
            memmove(seg + 1, seg, sizeof(int) * (x - 1));
            seg[0] = t;
        }
    }
    need_eof(r);
    for (int i = 1; i <= n; i++)
        if (a[i] != i) invalid("final sequence is not sorted (position " + std::to_string(i) + ")");

    double T = (double)m;
    char msg[200];
    if (m == 0) {
        finish(100.0, "OK: sorted with 0 operations");
    }
    double plow = 60.0 * std::max(0.0, (230.0 * n - T) / (207.0 * n));
    double pts;
    if (plow <= 60.0) pts = std::max(0.0, plow);
    else pts = log_band(23.0 * n / T);
    snprintf(msg, sizeof msg, "OK: n=%d x=%lld T=%lld reference=%d", n, x, m, 23 * n);
    finish(pts, msg);
}
