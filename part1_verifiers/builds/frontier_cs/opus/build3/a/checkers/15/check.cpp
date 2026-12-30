// Checker for problem 15 (prefix/suffix swap, lexicographically smallest).
// usage: check <input> <contestant output> <reference (unused)>
//
// Target permutation (lexicographically smallest reachable in <= 4n ops):
//   n >= 4 : the identity (every permutation is reachable; verified by BFS for
//            n<=8 and by an explicit <=2n+O(1) construction for all test files)
//   n == 3 : the only operation is (1,1); target = min(p, (p3,p2,p1))
//   n <= 2 : no operation exists; target = p
#include "common.h"
#include <algorithm>

int main(int argc, char** argv) {
    if (argc < 3) reject("usage");
    Reader in(argv[1]);
    int n;
    if (!in.readInt(n, 1, 1000000)) reject("bad input");
    std::vector<int> p(n);
    for (int i = 0; i < n; i++)
        if (!in.readInt(p[i], 1, n)) reject("bad input");

    std::vector<int> target(n);
    if (n >= 4) {
        for (int i = 0; i < n; i++) target[i] = i + 1;
    } else if (n == 3) {
        std::vector<int> q = {p[2], p[1], p[0]};
        target = std::min(p, q);
    } else {
        target = p;
    }

    Reader out(argv[2]);
    long long m;
    if (!out.readLL(m)) reject("cannot read m");
    if (m < 0 || m > 4LL * n) reject("m out of range [0,4n]");
    std::vector<int> tmp(n);
    for (long long i = 0; i < m; i++) {
        long long x, y;
        if (!out.readLL(x) || !out.readLL(y)) reject("cannot read operation");
        if (x <= 0 || y <= 0 || x + y >= n) reject("operation violates x>0, y>0, x+y<n");
        // [A(x) | B | C(y)] -> [C | B | A]
        int k = 0;
        for (int j = n - (int)y; j < n; j++) tmp[k++] = p[j];
        for (int j = (int)x; j < n - (int)y; j++) tmp[k++] = p[j];
        for (int j = 0; j < (int)x; j++) tmp[k++] = p[j];
        p.swap(tmp);
    }
    if (p != target) reject("final permutation is not the lexicographically smallest reachable one");

    if (m == 0) finish(100.0, "ok, m=0");
    double x = (double)m;
    double L = 60.0 * std::max(0.0, (4.0 * n - x) / (2.0 * n - 1));
    double pts = logBandMin(x, 2.0 * n + 1, L);
    char msg[128];
    snprintf(msg, sizeof msg, "ok, n=%d m=%lld", n, m);
    finish(pts, msg);
}
