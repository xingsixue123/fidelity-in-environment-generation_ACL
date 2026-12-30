// Checker for problem 15 (prefix/suffix swap permutation).
// Target permutation: for n >= 4 every permutation is reachable and the identity is reachable within
// 4n operations, so the lexicographically smallest reachable permutation is the identity.
// For n == 3 the only operation is (1,1) (swap p1,p3), so the target is min(p, swapped p).
#include "chk.h"
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check in out [ref]");
    Reader in(argv[1]), out(argv[2]);
    long long n;
    if (!in.readInt(n, 3, 1000000)) finish(0, "bad input");
    std::vector<int> p(n);
    for (auto& v : p) { long long t; in.readInt(t, 1, n); v = (int)t; }
    std::vector<int> target(n);
    if (n >= 4) { std::iota(target.begin(), target.end(), 1); }
    else { std::vector<int> q = p; std::swap(q[0], q[2]); target = std::min(p, q); }

    long long m;
    if (!out.readInt(m, 0, 4 * n)) fail("operation count missing or not in [0, 4n]");
    std::vector<int> buf(n);
    for (long long i = 0; i < m; i++) {
        long long x, y;
        if (!out.readInt(x, 1, n) || !out.readInt(y, 1, n))
            fail("operation " + std::to_string(i + 1) + " is malformed or out of range");
        if (x + y >= n) fail("operation " + std::to_string(i + 1) + " has x + y >= n");
        // [P | M | S] -> [S | M | P]
        int k = 0;
        for (long long t = n - y; t < n; t++) buf[k++] = p[t];
        for (long long t = x; t < n - y; t++) buf[k++] = p[t];
        for (long long t = 0; t < x; t++) buf[k++] = p[t];
        p.swap(buf);
    }
    if (!out.atEof()) fail("extra data after the operations");
    if (p != target) fail("final permutation is not the lexicographically smallest reachable one");
    double x = (double)m, A = 2.0 * n + 1;
    double L = 60.0 * std::max(0.0, (4.0 * n - x) / (2.0 * n - 1));
    finish(scoreMin(x, A, L), "OK n=" + std::to_string(n) + " m=" + std::to_string(m));
}
