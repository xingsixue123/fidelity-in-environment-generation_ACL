// Checker for problem 83: completely multiplicative +-1 function with small
// maximum absolute prefix sum.
#include "checker_common.h"
using namespace chk;

static void run(const char* inP, const char* outP, const char* refP) {
    Reader in(inP);
    if (!in.ok()) finish(0, "cannot open input");
    long long n = needInt(in, "n");
    if (n < 1 || n > 50000000) finish(0, "bad input");

    Reader ref(refP);
    long long R = 0;
    { std::string t; if (ref.ok() && ref.next(t) == 1) parseInt(t, R); }
    if (R <= 0) finish(0, "missing reference value");

    Reader out(outP);
    if (!out.ok()) reject("cannot open output");
    std::vector<signed char> f((size_t)n + 1, 0);
    for (long long i = 1; i <= n; ++i) {
        long long v = needInt(out, "f(i)");
        if (v != 1 && v != -1) reject("f(" + std::to_string(i) + ") is not +1 or -1");
        f[i] = (signed char)v;
    }
    needEnd(out);
    if (f[1] != 1) reject("f(1) must be 1 for a completely multiplicative function");

    // Smallest-prime-factor sieve; f is completely multiplicative iff
    // f(i) = f(p) * f(i/p) for every i >= 2 with smallest prime factor p < i.
    std::vector<int> spf((size_t)n + 1, 0);
    for (long long i = 2; i <= n; ++i) {
        if (spf[i] == 0) {
            spf[i] = (int)i;
            if (i * i <= n)
                for (long long j = i * i; j <= n; j += i)
                    if (spf[j] == 0) spf[j] = (int)i;
        }
    }
    for (long long i = 2; i <= n; ++i) {
        int p = spf[i];
        if (p != i && f[i] != f[p] * f[i / p])
            reject("not completely multiplicative at i=" + std::to_string(i));
    }
    long long s = 0, Mx = 0;
    for (long long i = 1; i <= n; ++i) {
        s += f[i];
        Mx = std::max(Mx, s < 0 ? -s : s);
    }
    double P;
    double L = 0;
    if (Mx == 0) P = 100;
    else {
        L = 60.0 * (double)R / (double)Mx;
        P = bandScore(L, (double)R / (double)Mx);
    }
    char msg[200];
    std::snprintf(msg, sizeof msg, "OK M=%lld R=%lld lowband=%.6f", Mx, R, L);
    finish(P, msg);
}
CHECKER_MAIN(run)
