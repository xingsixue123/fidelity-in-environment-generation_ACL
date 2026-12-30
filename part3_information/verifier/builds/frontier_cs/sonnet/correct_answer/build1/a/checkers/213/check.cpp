// Problem 213: sort a permutation with cyclic shifts of windows of one fixed length x, within 230*n operations.
#include "ckcommon.h"
using namespace std;

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    Reader in;
    if (!in.open(argv[1])) finish(0, "cannot open input");
    long long n;
    if (!in.readInt(n) || n < 1 || n > 1000000) finish(0, "bad input");
    vector<int> a(n);
    for (auto& v : a) { long long t; if (!in.readInt(t)) finish(0, "bad input"); v = (int)t; }

    Reader out;
    if (!out.open(argv[2], 64ULL << 20)) finish(0, "cannot open output");
    long long x, m;
    if (!out.readInt(x) || !out.readInt(m)) finish(0, "missing x or m");
    long long maxOps = 230LL * n;
    if (m < 0 || m > maxOps) finish(0, "operation count out of range");
    // with no operations at all the chosen length is irrelevant, so x = 0 is tolerated there
    if (x > n || x < (m == 0 ? 0 : 1)) finish(0, "segment length x out of range");
    for (long long i = 0; i < m; i++) {
        long long l, r, d;
        if (!out.readInt(l) || !out.readInt(r) || !out.readInt(d)) finish(0, "missing operation");
        if (l < 1 || r > n || l > r || r - l + 1 != x) finish(0, "invalid segment");
        if (d != 0 && d != 1) finish(0, "invalid direction");
        if (x > 1) {
            if (d == 0) rotate(a.begin() + (l - 1), a.begin() + l, a.begin() + r);          // left: first element goes to the end
            else rotate(a.begin() + (l - 1), a.begin() + (r - 1), a.begin() + r);           // right: last element goes to the front
        }
    }
    for (int i = 0; i < n; i++) if (a[i] != i + 1) finish(0, "sequence is not sorted");
    double P;
    if (m == 0) P = 100;
    else {
        double T = (double)m, N = (double)n;
        double L = 60.0 * max(0.0, (230.0 * N - T) / (207.0 * N));
        P = logBand(L, 23.0 * N / T);
    }
    char b[128]; snprintf(b, sizeof b, "ok: x=%lld ops=%lld", x, m);
    finish(P, b);
}
