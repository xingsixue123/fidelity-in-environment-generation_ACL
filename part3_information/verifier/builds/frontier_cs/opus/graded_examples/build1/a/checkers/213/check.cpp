// Checker for problem 213 (sort permutation with cyclic shifts of fixed-length segments).
#include "common.h"
using namespace chk;

int main(int argc, char **argv) {
    if (argc < 3) finish(0, "usage: check <in> <out> [ref]");
    Reader in, out;
    if (!in.open(argv[1])) finish(0, "cannot open input");
    if (!out.open(argv[2])) fail("cannot open contestant output");
    long long n = readInt(in, 1, 1000000, "n");
    std::vector<int> a(n);
    for (long long i = 0; i < n; i++) a[i] = (int)readInt(in, 1, n, "a_i");

    long long x = readInt(out, 1, n, "x (segment length, 1..n)");
    long long m = readInt(out, 0, 230 * n, "m (0..230n)");
    for (long long k = 0; k < m; k++) {
        long long l = readInt(out, 1, n, "l");
        long long r = readInt(out, 1, n, "r");
        long long d = readInt(out, 0, 1, "d");
        if (l > r || r - l + 1 != x)
            fail("operation " + std::to_string(k + 1) + ": r-l+1 must equal x");
        int *b = a.data() + (l - 1);
        if (x > 1) {
            if (d == 0) std::rotate(b, b + 1, b + x);        // left shift
            else std::rotate(b, b + x - 1, b + x);          // right shift
        }
    }
    for (long long i = 0; i < n; i++)
        if (a[i] != i + 1) fail("sequence is not sorted after all operations");

    double T = (double)m;
    double Plow = 60.0 * std::max(0.0, (230.0 * n - T) / (207.0 * n));
    double P;
    if (m == 0) P = 100;
    else if (Plow <= 60) P = std::max(0.0, Plow);
    else P = std::min(100.0, 60 + std::log(23.0 * n / T));
    finish(P, "OK x=" + std::to_string(x) + " T=" + std::to_string(m));
}
