// Checker for problem 15 (prefix/suffix swap sorting).
#include <bits/stdc++.h>
#include "common.h"
using namespace std;

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <in> <out> [ref]");
    Reader in, out;
    if (!in.open(argv[1])) finish(0, "cannot open input");
    if (!out.open(argv[2])) reject("cannot open output");
    string t;
    long long n;
    if (!in.token(t) || !parse_ll(t, n) || n < 3 || n > 1000000) finish(0, "bad input");
    vector<int> p(n);
    for (int i = 0; i < n; i++) { long long v; in.token(t); parse_ll(t, v); p[i] = (int)v; }

    // Target: lexicographically smallest permutation reachable with <= 4n operations.
    // n >= 4: the operations generate the full symmetric group (verified by BFS for n=4..8, and the
    // standard constructive argument), and the identity is reachable well within 4n operations.
    // n == 3: the only operation is (1,1), an involution, so the reachable set is {p, op(p)}.
    vector<int> target(n);
    if (n == 3) {
        vector<int> q = {p[2], p[1], p[0]};
        target = min(p, q);
    } else {
        for (int i = 0; i < n; i++) target[i] = i + 1;
    }

    long long m = read_int(out, 0, 4 * n, "m (number of operations)");
    vector<int> cur = p, tmp(n);
    for (long long k = 0; k < m; k++) {
        long long x = read_int(out, 1, n, "x");
        long long y = read_int(out, 1, n, "y");
        if (x + y >= n) reject("operation " + to_string(k + 1) + ": x+y must be < n");
        // [A|B|C] -> [C|B|A]
        int pos = 0;
        for (long long i = n - y; i < n; i++) tmp[pos++] = cur[i];
        for (long long i = x; i < n - y; i++) tmp[pos++] = cur[i];
        for (long long i = 0; i < x; i++) tmp[pos++] = cur[i];
        cur.swap(tmp);
    }
    if (cur != target) reject("final permutation is not the lexicographically smallest reachable one");

    double P;
    if (m == 0) P = 100;
    else {
        double low = 60.0 * max(0.0, (4.0 * n - m) / (2.0 * n - 1));
        double r = (2.0 * n + 1) / (double)m;
        P = band_points(low, r);
    }
    char buf[128];
    snprintf(buf, sizeof buf, "OK m=%lld n=%lld", m, n);
    finish(P, buf);
}
