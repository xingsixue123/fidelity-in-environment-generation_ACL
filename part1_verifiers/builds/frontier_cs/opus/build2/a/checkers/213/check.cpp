// Checker for problem 213 (sort a permutation with cyclic shifts of a fixed-length window).
#include "common.h"
#include <algorithm>
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <input> <output> [ref]");
    Reader in(argv[1]);
    long long n;
    if (!in.readInt(n, 1, 10000000)) finish(0, "bad input file");
    std::vector<int> a(n + 1);
    for (long long i = 1; i <= n; ++i) { long long v; if (!in.readInt(v, 1, n)) finish(0, "bad input file"); a[i] = (int)v; }

    Reader out(argv[2]);
    long long x, m;
    if (!out.readLL(x)) fail("cannot read x");
    if (x < 1 || x > n) fail("x = " + std::to_string(x) + " is outside [1, n]");
    if (!out.readLL(m)) fail("cannot read m");
    const long long limit = 230LL * n;
    if (m < 0 || m > limit) fail("m = " + std::to_string(m) + " is outside [0, 230n]");
    for (long long i = 0; i < m; ++i) {
        long long l, r, d;
        if (!out.readLL(l) || !out.readLL(r) || !out.readLL(d)) fail("cannot read operation " + std::to_string(i + 1));
        if (l < 1 || r > n || l > r || r - l + 1 != x || (d != 0 && d != 1))
            fail("operation " + std::to_string(i + 1) + " is invalid: " + std::to_string(l) + " " + std::to_string(r) + " " + std::to_string(d));
        if (d == 0) std::rotate(a.begin() + l, a.begin() + l + 1, a.begin() + r + 1);   // left: leftmost goes to the right end
        else        std::rotate(a.begin() + l, a.begin() + r, a.begin() + r + 1);       // right: rightmost goes to the left end
    }
    for (long long i = 1; i <= n; ++i)
        if (a[i] != i) fail("sequence is not sorted after the operations (position " + std::to_string(i) + ")");

    double pts;
    if (m == 0) pts = 100.0;
    else {
        double T = (double)m;
        double Plow = 60.0 * std::max(0.0, (230.0 * n - T) / (207.0 * n));
        pts = bandScore(Plow, 23.0 * n / T);
    }
    finish(pts, "OK x=" + std::to_string(x) + " T=" + std::to_string(m) + " n=" + std::to_string(n));
}
