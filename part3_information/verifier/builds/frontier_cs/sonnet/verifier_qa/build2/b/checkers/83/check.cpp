// Problem 83: completely multiplicative +-1 function with small prefix sums.
#include "common.h"
using namespace cc;

void run(const char* inPath, const char* outPath, const char*) {
    Input in(inPath);
    long long n = in.ll();
    const double Rref = 7.0;   // stored comparison value (owner-provided)
    Reader R;
    if (!R.open(outPath)) invalid("cannot open output");
    std::vector<signed char> f((size_t)n + 1, 0);
    for (long long i = 1; i <= n; i++) {
        long long v;
        if (!rd_int(R, v)) invalid("missing / malformed value");
        if (v != 1 && v != -1) invalid("value is not +-1");
        f[i] = (signed char)v;
    }
    if (!R.rest_blank()) invalid("extra content after n values");
    if (f[1] != 1) invalid("f(1) must be 1");
    // smallest prime factor sieve
    std::vector<int> spf((size_t)n + 1, 0);
    std::vector<int> primes;
    for (long long i = 2; i <= n; i++) {
        if (!spf[i]) { spf[i] = (int)i; primes.push_back((int)i); }
        for (int p : primes) {
            if (p > spf[i] || (long long)p * i > n) break;
            spf[(size_t)p * i] = p;
        }
    }
    long long s = 0, M = 0;
    for (long long i = 1; i <= n; i++) {
        if (i >= 2) {
            int p = spf[i];
            if (f[i] != f[p] * f[i / p]) invalid("not completely multiplicative");
        }
        s += f[i];
        M = std::max(M, s < 0 ? -s : s);
    }
    printf("M=%lld\n", M);
    double P;
    if (M == 0) P = 100.0;
    else {
        double L = 60.0 * Rref / (double)M;
        P = (L <= 60.0) ? L : std::min(100.0, 60.0 + ln_(Rref / (double)M));
    }
    done(P);
}
