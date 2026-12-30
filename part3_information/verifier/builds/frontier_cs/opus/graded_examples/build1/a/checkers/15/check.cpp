// Checker for problem 15 (prefix/suffix swap to lexicographically smallest permutation).
#include "common.h"
using namespace chk;

int main(int argc, char **argv) {
    if (argc < 3) finish(0, "usage: check <in> <out> [ref]");
    Reader in, out;
    if (!in.open(argv[1])) finish(0, "cannot open input");
    if (!out.open(argv[2])) fail("cannot open contestant output");
    long long n = readInt(in, 1, 1000000, "n");
    std::vector<int> p(n);
    for (long long i = 0; i < n; i++) p[i] = (int)readInt(in, 1, n, "p_i");

    // Target: lexicographically smallest permutation reachable within 4n operations.
    // n>=4: every permutation is reachable (verified by BFS for n=4..9, the operation graph is
    // connected and its diameter is far below 4n), so the target is the identity.
    // n==3: only operation (1,1) exists, an involution swapping p1 and p3.
    std::vector<int> target(n);
    if (n == 3) {
        std::vector<int> q = {p[2], p[1], p[0]};
        target = std::min(p, q);
    } else if (n <= 2) {
        target = p;  // no operation possible at all (x>0,y>0,x+y<n impossible)
    } else {
        for (int i = 0; i < n; i++) target[i] = i + 1;
    }

    long long m = readInt(out, 0, 4 * n, "m (must be 0..4n)");
    std::vector<int> cur = p, tmp(n);
    for (long long k = 0; k < m; k++) {
        long long x = readInt(out, 1, n, "x");
        long long y = readInt(out, 1, n, "y");
        if (x + y >= n) fail("operation " + std::to_string(k + 1) + ": x+y must be < n");
        // [P | M | S] -> [S | M | P]
        int t = 0;
        for (long long i = n - y; i < n; i++) tmp[t++] = cur[i];
        for (long long i = x; i < n - y; i++) tmp[t++] = cur[i];
        for (long long i = 0; i < x; i++) tmp[t++] = cur[i];
        cur.swap(tmp);
    }
    if (cur != target) fail("final permutation is not the lexicographically smallest reachable one");

    double xd = (double)m;
    double L = 60.0 * std::max(0.0, (4.0 * n - xd) / (2.0 * n - 1));
    double a = 2.0 * n + 1;
    double P;
    if (m == 0) P = 100;
    else if (L <= 60) P = L;
    else P = std::min(100.0, 60 + std::log(a / xd));
    finish(P, "OK m=" + std::to_string(m));
}
