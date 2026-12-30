// Checker for problem 15 (prefix/suffix swap sorting).
// usage: check <input> <output> <ref>
#include "ckcommon.h"
#include <algorithm>
using namespace ck;

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check in out [ref]");
    FILE* fin = fopen(argv[1], "r");
    if (!fin) finish(0, "cannot open input");
    int n;
    if (fscanf(fin, "%d", &n) != 1 || n < 1) finish(0, "bad input");
    std::vector<int> p(n);
    for (auto& v : p) if (fscanf(fin, "%d", &v) != 1) finish(0, "bad input");
    fclose(fin);

    // Lexicographically smallest permutation reachable with <= 4n operations.
    // n>=4: every permutation is reachable (exhaustive BFS for n<=8 gives diameter <= 6;
    // for the n=1000 tests a constructive solver sorts within ~1990 < 4n operations).
    // n=3: the only operation is (1,1) = reversal, an involution -> min(p, reverse(p)).
    // n<=2: no operation is possible.
    std::vector<int> target(n);
    if (n >= 4) {
        for (int i = 0; i < n; i++) target[i] = i + 1;
    } else if (n == 3) {
        std::vector<int> r(p.rbegin(), p.rend());
        target = std::min(p, r);
    } else {
        target = p;
    }

    Reader R(argv[2]);
    long long m;
    if (!read_ll(R, m)) reject("cannot read m");
    if (m < 0) reject("negative m");
    if (m > 4LL * n) reject("more than 4n operations");
    std::vector<int> q(n), cur = p;
    for (long long i = 0; i < m; i++) {
        long long x, y;
        if (!read_ll(R, x) || !read_ll(R, y)) reject("cannot read operation " + std::to_string(i + 1));
        if (x <= 0 || y <= 0 || x + y >= n) reject("operation " + std::to_string(i + 1) + " violates x>0, y>0, x+y<n");
        int k = 0;
        for (int t = n - (int)y; t < n; t++) q[k++] = cur[t];
        for (int t = (int)x; t < n - (int)y; t++) q[k++] = cur[t];
        for (int t = 0; t < (int)x; t++) q[k++] = cur[t];
        cur.swap(q);
    }
    if (cur != target) reject("final permutation is not the lexicographically smallest reachable one");

    double x = (double)m, a = 2.0 * n + 1;
    double P;
    if (m == 0) P = 100;
    else {
        double L = 60.0 * std::max(0.0, (4.0 * n - x) / (2.0 * n - 1));
        P = log_band_min(L, a, x);
    }
    printf("m=%lld n=%d reference=%.0f\n", m, n, a);
    finish(P);
}
