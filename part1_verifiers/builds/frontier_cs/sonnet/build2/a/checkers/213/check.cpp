// Problem 213: Sequence Shift.  Sort a permutation using m cyclic shifts of one fixed segment length x.
#include "common.h"
using namespace std;

static double run(int argc, char** argv) {
    if (argc < 3) fail("usage");
    Reader in(argv[1]);
    if (!in.ok()) fail("cannot open input");
    int n = (int)in.needLL("n");
    vector<int> a(n);
    for (int i = 0; i < n; i++) a[i] = (int)in.needLL("a_i");

    Reader out(argv[2]);
    if (!out.ok()) fail("cannot open output");
    long long x = out.needLL("x");
    if (x < 1 || x > n) fail("segment length x out of range [1,n]");
    long long m = out.needLL("m");
    if (m < 0 || m > 230LL * n) fail("number of operations m out of range [0,230n]");
    for (long long i = 0; i < m; i++) {
        long long l = out.needLL("l"), r = out.needLL("r"), d = out.needLL("d");
        if (l < 1 || r > n || l > r) fail("bad segment bounds in op " + to_string(i + 1));
        if (r - l + 1 != x) fail("segment length differs from x in op " + to_string(i + 1));
        if (d != 0 && d != 1) fail("direction must be 0 or 1");
        if (x > 1) {
            if (d == 0)
                rotate(a.begin() + (l - 1), a.begin() + l, a.begin() + r);      // leftmost -> rightmost
            else
                rotate(a.begin() + (l - 1), a.begin() + (r - 1), a.begin() + r);  // rightmost -> leftmost
        }
    }
    if (!out.atEOF()) fail("trailing garbage after the last operation");
    for (int i = 0; i < n; i++)
        if (a[i] != i + 1) fail("final sequence is not sorted");

    double T = (double)m;
    if (m == 0) return 100;
    double N = n;
    double plow = 60.0 * max(0.0, (230.0 * N - T) / (207.0 * N));
    if (plow <= 60.0) return max(0.0, plow);
    return upperBranch(23.0 * N, T);
}
int main(int argc, char** argv) { return guardedMain([&] { return run(argc, argv); }); }
