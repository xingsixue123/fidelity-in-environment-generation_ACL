// Checker for problem 213 (sorting by cyclic shifts of a fixed-length segment).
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
    std::vector<int> a(n + 1);
    for (int i = 1; i <= n; i++) if (fscanf(fin, "%d", &a[i]) != 1) finish(0, "bad input");
    fclose(fin);

    Reader R(argv[2]);
    long long x, m;
    if (!read_ll(R, x)) reject("cannot read x");
    if (x < 1 || x > n) reject("x out of range [1, n]");
    if (!read_ll(R, m)) reject("cannot read m");
    if (m < 0) reject("negative m");
    if (m > 230LL * n) reject("more than 230n operations");
    for (long long i = 0; i < m; i++) {
        long long l, r, d;
        if (!read_ll(R, l) || !read_ll(R, r) || !read_ll(R, d))
            reject("cannot read operation " + std::to_string(i + 1));
        if (l < 1 || r > n || l > r || r - l + 1 != x || (d != 0 && d != 1))
            reject("operation " + std::to_string(i + 1) + " is malformed");
        int L = (int)l, Rr = (int)r;
        if (L == Rr) continue;
        if (d == 0) {  // left: leftmost element moves to the rightmost position
            int t = a[L];
            std::memmove(&a[L], &a[L + 1], sizeof(int) * (Rr - L));
            a[Rr] = t;
        } else {       // right: rightmost element moves to the leftmost position
            int t = a[Rr];
            std::memmove(&a[L + 1], &a[L], sizeof(int) * (Rr - L));
            a[L] = t;
        }
    }
    for (int i = 1; i <= n; i++) if (a[i] != i) reject("sequence is not sorted after the operations");

    double T = (double)m, aref = 23.0 * n;
    double P;
    if (m == 0) P = 100;
    else {
        double Plow = 60.0 * std::max(0.0, (230.0 * n - T) / (207.0 * n));
        P = log_band_min(Plow, aref, T);
    }
    printf("T=%lld n=%d reference=%.0f\n", m, n, aref);
    finish(P);
}
