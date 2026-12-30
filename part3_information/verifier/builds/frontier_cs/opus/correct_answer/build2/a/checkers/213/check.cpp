// Checker for problem 213 (Sequence Shift): sort with cyclic shifts of a fixed window length x.
#include "chk.h"
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check in out [ref]");
    Reader in(argv[1]), out(argv[2]);
    long long n;
    if (!in.readInt(n, 1, 100000)) finish(0, "bad input");
    std::vector<int> a(n);
    for (auto& v : a) { long long t; in.readInt(t, 1, n); v = (int)t; }

    long long x, m;
    if (!out.readInt(x, 1, n)) fail("segment length x missing or not in [1,n]");
    if (!out.readInt(m, 0, 230 * n)) fail("operation count missing or not in [0, 230n]");
    for (long long i = 0; i < m; i++) {
        long long l, r, d;
        if (!out.readInt(l, 1, n) || !out.readInt(r, 1, n) || !out.readInt(d, 0, 1))
            fail("operation " + std::to_string(i + 1) + " is malformed or out of range");
        if (l > r || r - l + 1 != x) fail("operation " + std::to_string(i + 1) + " does not have length x");
        if (d == 0) std::rotate(a.begin() + (l - 1), a.begin() + l, a.begin() + r);       // left shift
        else std::rotate(a.begin() + (l - 1), a.begin() + (r - 1), a.begin() + r);         // right shift
    }
    if (!out.atEof()) fail("extra data after the operations");
    for (long long i = 0; i < n; i++) if (a[i] != i + 1) fail("sequence is not sorted at the end");
    double T = (double)m, A = 23.0 * n;
    double Plow = 60.0 * std::max(0.0, (230.0 * n - T) / (207.0 * n));
    double p;
    if (T == 0) p = 100;
    else if (Plow <= 60) p = std::max(0.0, Plow);
    else p = std::min(100.0, 60 + std::log(A / T));
    finish(p, "OK n=" + std::to_string(n) + " x=" + std::to_string(x) + " T=" + std::to_string(m));
}
