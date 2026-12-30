// Checker for problem 15 (prefix/suffix swap sorting).
// Usage: check <input> <contestant output> <reference (unused)>
#include "ckio.h"
#include <vector>
#include <algorithm>

int main(int argc, char** argv) {
    if (argc < 3) fail("usage: check in out [ref]");
    Reader in(argv[1]);
    long long n;
    if (!in.read_int(n, 3, 1000000)) fail("bad input file");
    std::vector<int> p(n);
    for (long long i = 0; i < n; i++) {
        long long v;
        if (!in.read_int(v, 1, n)) fail("bad input file");
        p[i] = (int)v;
    }
    // Target: lexicographically smallest permutation reachable within 4n operations.
    // n == 3: the only operation is (1,1) (swap first and last), so the reachable set is {p, swap(p)}.
    // n >= 4: every permutation can be sorted within 4n operations (see DECISIONS.md), so the target is
    //         the identity, the global lexicographic minimum.
    std::vector<int> target(n);
    if (n == 3) {
        std::vector<int> q = p;
        std::swap(q[0], q[2]);
        target = std::min(p, q);
    } else {
        for (int i = 0; i < n; i++) target[i] = i + 1;
    }

    Reader out(argv[2]);
    if (!out.ok()) fail("cannot open output");
    long long m;
    if (!out.read_int(m, 0, 4 * n)) fail("first token must be the operation count m in [0, 4n=%lld]", 4 * n);
    std::vector<int> buf(n);
    for (long long k = 0; k < m; k++) {
        long long x, y;
        if (!out.read_int(x, 1, n) || !out.read_int(y, 1, n)) fail("operation %lld: missing or malformed x y", k + 1);
        if (x + y >= n) fail("operation %lld: x+y must be < n (x=%lld y=%lld)", k + 1, x, y);
        // [A | B | C] -> [C | B | A], |A| = x, |C| = y
        int pos = 0;
        for (long long i = n - y; i < n; i++) buf[pos++] = p[i];
        for (long long i = x; i < n - y; i++) buf[pos++] = p[i];
        for (long long i = 0; i < x; i++) buf[pos++] = p[i];
        p.swap(buf);
    }
    if (!out.at_eof()) fail("extra data after %lld operations", m);
    if (p != target) fail("final permutation is not the lexicographically smallest reachable one");

    double x = (double)m;
    if (m == 0) {
        note("OK m=0");
        finish(100.0);
    }
    double a = 2.0 * n + 1.0;
    double low = 60.0 * std::max(0.0, (4.0 * n - x) / (2.0 * n - 1.0));
    double pts = log_band(low, a / x);
    note("OK m=%lld reference=%.0f", m, a);
    finish(pts);
}
