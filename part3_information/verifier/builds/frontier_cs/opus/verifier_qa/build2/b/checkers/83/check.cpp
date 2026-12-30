// Checker for problem 83: completely multiplicative +-1 function with small prefix sums.
#include "checklib.h"

using namespace chk;

int main(int argc, char **argv) {
    usageCheck(argc);
    Reader in(argv[1]);
    long long n;
    if (!in.readLooseInt(n) || n < 1 || n > 20000000) finish(0.0, "bad test input");

    // Reference value R: from the reference file ("R <value>"), else the stored value 7
    // (max |prefix sum| up to 1e6 of the stored comparison function).
    long long R = 7;
    {
        std::string ref = slurp(argc > 3 ? argv[3] : nullptr), v;
        if (refValue(ref, "R", v)) {
            long long t = std::atoll(v.c_str());
            if (t > 0) R = t;
        }
    }

    Reader out(argv[2]);
    checkOutputFile(out);
    std::vector<signed char> f(n + 1, 0);
    for (long long i = 1; i <= n; ++i) {
        long long v;
        if (out.readInt(v, -1, 1) != TOK_OK || v == 0)
            reject(fmt("f(%lld): expected 1 or -1", i));
        f[i] = (signed char)v;
    }
    if (!out.atEOF()) reject("extra content after the n values");

    // Complete multiplicativity <=> f(1)=1 and f(i) = f(p) f(i/p) for p = smallest prime factor.
    if (f[1] != 1) reject("f(1) must be 1 for a completely multiplicative function");
    std::vector<int> spf(n + 1, 0);
    for (long long i = 2; i <= n; ++i) {
        if (spf[i] == 0) {
            for (long long j = i; j <= n; j += i)
                if (spf[j] == 0) spf[j] = (int)i;
        }
        long long p = spf[i];
        if (p != i && f[i] != f[p] * f[i / p])
            reject(fmt("not completely multiplicative: f(%lld) != f(%lld)*f(%lld)", i, p, i / p));
    }

    long long s = 0, M = 0;
    for (long long i = 1; i <= n; ++i) {
        s += f[i];
        M = std::max(M, s < 0 ? -s : s);
    }
    double P;
    if (M == 0)
        P = 100.0;
    else
        P = bandScore(60.0 * (double)R / (double)M, (double)R / (double)M);
    finish(P, fmt("OK: M=%lld R=%lld", M, R));
}
