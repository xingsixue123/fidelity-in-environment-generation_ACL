// Checker for problem 229 (LIS after 10 range additions).
// usage: check <input> <contestant output> [reference (unused)]
#include <bits/stdc++.h>
#include "tok.h"
using namespace std;

int main(int argc, char **argv) {
    if (argc < 3) finish(0, "usage: check in out [ref]");
    long long n, x;
    vector<long long> t;
    {
        TokReader in(argv[1]);
        if (!in.readInt(n, 1, 10000000) || !in.readInt(x, 0, 1000000000000LL)) finish(0, "bad input file");
        t.resize((size_t)n);
        for (long long i = 0; i < n; i++)
            if (!in.readInt(t[i], -1000000000000LL, 1000000000000LL)) finish(0, "bad input file");
    }
    TokReader out(argv[2]);
    long long claim;
    if (!out.readInt(claim, 0, n)) finish(0, "invalid: first line must be an integer length in [0,n]");
    vector<long long> diff((size_t)n + 1, 0);
    for (int k = 0; k < 10; k++) {
        long long l, r, d;
        if (!out.readInt(l, 1, n) || !out.readInt(r, 1, n) || !out.readInt(d, -x, x))
            finish(0, "invalid: expected 10 operations 'l r d' with 1<=l<=r<=n and -x<=d<=x");
        if (l > r) finish(0, "invalid: operation with l > r");
        diff[l - 1] += d;
        diff[r] -= d;
    }
    if (!out.atEOF()) finish(0, "invalid: extra tokens after the 10 operations");
    // values stay within |t| + 10*x <= ~1.1e13, far inside int64
    vector<long long> tails;
    long long run = 0;
    for (long long i = 0; i < n; i++) {
        run += diff[i];
        long long v = t[i] + run;
        auto it = lower_bound(tails.begin(), tails.end(), v);  // strictly increasing LIS
        if (it == tails.end()) tails.push_back(v); else *it = v;
    }
    long long actual = (long long)tails.size();
    if (claim > actual) {
        char b[200];
        snprintf(b, sizeof b, "invalid: claimed length %lld exceeds the LIS %lld obtained after the operations", claim, actual);
        finish(0, b);
    }
    double len = (double)claim, nd = (double)n;
    double Plow = 100.0 * len / nd;
    double P = (Plow <= 60.0) ? max(0.0, Plow) : min(100.0, 60.0 + log(len / (0.6 * nd)));
    char b[200];
    snprintf(b, sizeof b, "OK claimed=%lld achieved_LIS=%lld n=%lld", claim, actual, n);
    finish(P, b);
}
