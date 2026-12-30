// Checker for problem 83 (completely multiplicative +-1 function with small prefix sums).
// usage: check <input> <contestant output> <reference file: R = comparison max |prefix sum|>
#include <bits/stdc++.h>
#include "tok.h"
using namespace std;

int main(int argc, char **argv) {
    if (argc < 3) finish(0, "usage: check in out [ref]");
    long long n;
    {
        TokReader in(argv[1]);
        if (!in.readInt(n, 1, 20000000)) finish(0, "bad input file");
    }
    double R = -1;
    if (argc >= 4) {
        TokReader rf(argv[3]);
        long long r;
        if (rf.ok() && rf.readInt(r, 1, 1000000000)) R = (double)r;
    }
    if (R <= 0) R = 6;  // fallback: value stored in ref/1.ref (base-3 construction + DP repair)

    TokReader out(argv[2]);
    vector<signed char> f((size_t)n + 1, 0);
    for (long long i = 1; i <= n; i++) {
        long long v;
        if (!out.readInt(v, -1, 1) || v == 0) finish(0, "invalid: expected n integers, each 1 or -1");
        f[i] = (signed char)v;
    }
    if (!out.atEOF()) finish(0, "invalid: extra tokens after the n values");
    if (f[1] != 1) finish(0, "invalid: f(1) must be 1 for a completely multiplicative function");
    // smallest prime factor sieve; complete multiplicativity <=> f(i) = f(p) f(i/p) for p = spf(i)
    vector<int> spf((size_t)n + 1, 0);
    vector<int> primes;
    for (long long i = 2; i <= n; i++) {
        if (spf[i] == 0) { spf[i] = (int)i; primes.push_back((int)i); }
        for (int p : primes) {
            if (p > spf[i] || (long long)p * i > n) break;
            spf[(size_t)p * i] = p;
        }
    }
    for (long long i = 2; i <= n; i++) {
        int p = spf[i];
        if (p != i && f[i] != f[p] * f[i / p]) {
            char b[200];
            snprintf(b, sizeof b, "invalid: f(%lld) != f(%d)*f(%lld)", i, p, i / p);
            finish(0, b);
        }
    }
    long long s = 0, M = 0;
    for (long long i = 1; i <= n; i++) { s += f[i]; M = max(M, llabs(s)); }
    double x = (double)M;
    double P;
    if (M == 0) P = 100;  // cannot happen for valid output (|S_1| = 1), kept for completeness
    else {
        double L = 60.0 * R / x;
        P = (L <= 60.0) ? L : min(100.0, 60.0 + log(R / x));
    }
    char b[200];
    snprintf(b, sizeof b, "OK M=%lld reference R=%.0f", M, R);
    finish(P, b);
}
