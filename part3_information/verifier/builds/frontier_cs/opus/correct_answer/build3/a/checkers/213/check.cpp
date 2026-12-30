// Checker for problem 213 (sort with cyclic shifts of a fixed-length window).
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
    if (!in.token(t) || !parse_ll(t, n) || n < 1 || n > 100000) finish(0, "bad input");
    vector<int> a(n);
    for (int i = 0; i < n; i++) { long long v = 0; in.token(t); parse_ll(t, v); a[i] = (int)v; }

    long long x = read_int(out, 1, n, "x (segment length)");
    long long m = read_int(out, 0, 230 * n, "m (number of operations)");
    for (long long k = 0; k < m; k++) {
        long long l = read_int(out, 1, n, "l");
        long long r = read_int(out, 1, n, "r");
        long long d = read_int(out, 0, 1, "d");
        if (r - l + 1 != x) reject("operation " + to_string(k + 1) + ": r-l+1 != x");
        int* b = a.data() + (l - 1);
        int* e = a.data() + r;  // exclusive
        if (d == 0) std::rotate(b, b + 1, e);       // left shift: leftmost goes to the right end
        else std::rotate(b, e - 1, e);              // right shift: rightmost goes to the left end
    }
    for (int i = 0; i < n; i++)
        if (a[i] != i + 1) reject("sequence is not sorted after all operations");

    double P;
    if (m == 0) P = 100;
    else {
        double low = 60.0 * max(0.0, (230.0 * n - m) / (207.0 * n));
        double r = 23.0 * n / (double)m;
        P = band_points(low, r);
    }
    char buf[128];
    snprintf(buf, sizeof buf, "OK x=%lld T=%lld n=%lld", x, m, n);
    finish(P, buf);
}
