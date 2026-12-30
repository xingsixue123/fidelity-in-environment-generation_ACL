// Problem 213: sort a permutation with cyclic shifts of one fixed segment length x (<= 230n operations).
// usage: check <input> <contestant output> <reference (unused)>
#include "tok.h"

int main(int argc, char** argv) {
    install_guard();
    if (argc < 3) grader_failure("usage");
    FILE* fin = fopen(argv[1], "r");
    if (!fin) grader_failure("cannot open input");
    int n;
    if (fscanf(fin, "%d", &n) != 1 || n < 1) grader_failure("bad input");
    vector<int> a(n);
    for (auto& v : a) if (fscanf(fin, "%d", &v) != 1) grader_failure("bad input perm");
    fclose(fin);

    Reader rd(argv[2]);
    if (!rd.opened()) fail("cannot open output");
    IntIn in(rd);
    long long x;
    if (!in.next(x)) fail("empty output");
    if (x < 1 || x > n) fail("segment length x must be in [1,n]");
    long long m = in.need("m");
    if (m < 0 || m > 230LL * n) fail("operation count out of range [0,230n]");
    for (long long i = 0; i < m; i++) {
        long long l = in.need("l"), r = in.need("r"), d = in.need("d");
        if (l < 1 || r > n || l > r || r - l + 1 != x) fail("operation " + to_string(i + 1) + ": bad interval");
        if (d != 0 && d != 1) fail("operation " + to_string(i + 1) + ": direction must be 0 or 1");
        if (x == 1) continue;
        if (d == 0) rotate(a.begin() + (l - 1), a.begin() + l, a.begin() + r);          // leftmost -> rightmost
        else rotate(a.begin() + (l - 1), a.begin() + (r - 1), a.begin() + r);           // rightmost -> leftmost
    }
    if (!rd.only_ws_left()) fail("extra output after the answer");
    for (int i = 0; i < n; i++) if (a[i] != i + 1) fail("final sequence is not sorted");

    double T = (double)m, P;
    if (m == 0) P = 100;
    else {
        double Pl = 60.0 * max(0.0, (230.0 * n - T) / (207.0 * n));
        if (Pl <= 60.0) P = Pl;
        else P = min(100.0, 60.0 + log(23.0 * n / T));
    }
    char buf[100];
    snprintf(buf, sizeof buf, "ok: n=%d x=%lld ops=%lld", n, x, m);
    finish(P, buf);
}
