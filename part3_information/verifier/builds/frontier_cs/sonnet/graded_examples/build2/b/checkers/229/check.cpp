// Checker for 229: LIS after at most 10 range additions
#include "tok.h"
#include <vector>
#include <algorithm>

int main(int argc, char** argv) {
    if (argc < 3) { printf("usage\nPOINTS 0\n"); return 0; }
    long long n, X;
    std::vector<long long> a;
    {
        FILE* f = fopen(argv[1], "r");
        if (!f || fscanf(f, "%lld %lld", &n, &X) != 2) { printf("bad input\nPOINTS 0\n"); return 0; }
        a.resize(n);
        for (long long i = 0; i < n; i++)
            if (fscanf(f, "%lld", &a[i]) != 1) { printf("bad input\nPOINTS 0\n"); return 0; }
        fclose(f);
    }
    Tok t;
    if (!t.open(argv[2])) fail("cannot open output");
    char b[64];
    if (t.next(b, sizeof b) != 1) fail("missing length");
    long long claimed;
    if (!parseLL(b, claimed)) fail("length is not an integer");
    // operations: up to 10 lines of "l r d"
    std::vector<long long> diff(n + 2, 0);
    int ops = 0;
    for (;;) {
        int r = t.next(b, sizeof b);
        if (r == 0) break;
        if (r != 1) fail("malformed token");
        long long l, rr, d;
        if (!parseLL(b, l)) fail("l not an integer");
        if (t.next(b, sizeof b) != 1 || !parseLL(b, rr)) fail("missing / malformed r");
        if (t.next(b, sizeof b) != 1 || !parseLL(b, d)) fail("missing / malformed d");
        if (++ops > 10) fail("more than 10 operations");
        if (l < 1 || rr < l || rr > n) fail("bad interval");
        if (d < -X || d > X) fail("d out of range");
        diff[l] += d;
        diff[rr + 1] -= d;
    }
    long long cur = 0;
    std::vector<long long> tails;
    for (long long i = 1; i <= n; i++) {
        cur += diff[i];
        long long v = a[i - 1] + cur;
        // strictly increasing LIS
        auto it = std::lower_bound(tails.begin(), tails.end(), v);
        if (it == tails.end()) tails.push_back(v); else *it = v;
    }
    long long len = tails.size();
    if (claimed != len) {
        printf("claimed %lld but the actual LIS is %lld\n", claimed, len);
        fail("claimed length differs from the actual LIS");
    }
    double Pl = 100.0 * (double)len / (double)n;
    double P;
    if (Pl <= 60.0) P = std::max(0.0, Pl);
    else P = std::min(100.0, 60.0 + log((double)len / (0.6 * (double)n)));
    printf("len=%lld n=%lld ops=%d\n", len, n, ops);
    emit(P);
    return 0;
}
