// Checker for problem 83: completely multiplicative +-1 function with small prefix sums.
#include "tok.h"
#include <vector>
#include <algorithm>

int main(int argc, char **argv) {
    if (argc < 3) zero("usage: check <in> <out> [ref]");
    Reader in(argv[1]);
    long long n;
    if (!in.readInt(n) || n < 1 || n > 100000000) zero("bad input");
    long long R = -1;
    if (argc >= 4) { Reader rf(argv[3]); long long v; if (rf.readInt(v) && v > 0) R = v; }
    if (R <= 0) R = 7;   // stored comparison value for n = 10^6 (see DECISIONS.md)

    Reader out(argv[2]);
    std::vector<signed char> f(n + 1, 0);
    for (long long i = 1; i <= n; i++) {
        long long v;
        if (!out.readInt(v)) zero("cannot read f(i) (expected exactly n integers)");
        if (v != 1 && v != -1) zero("f(i) must be 1 or -1");
        f[i] = (signed char)v;
    }
    if (!out.atEof()) zero("extra data after n values");
    if (f[1] != 1) zero("f(1) must be 1 for a completely multiplicative function");
    // smallest prime factor sieve
    std::vector<int> spf(n + 1, 0);
    for (long long i = 2; i <= n; i++) if (!spf[i]) for (long long j = i; j <= n; j += i) if (!spf[j]) spf[j] = (int)i;
    for (long long k = 2; k <= n; k++) {
        int p = spf[k];
        if (p != k && f[k] != f[p] * f[k / p]) {
            char b[120]; std::snprintf(b, sizeof b, "not completely multiplicative at %lld = %d * %lld", k, p, k / p); zero(b);
        }
    }
    long long s = 0, M = 0;
    for (long long k = 1; k <= n; k++) { s += f[k]; M = std::max(M, s < 0 ? -s : s); }
    double P;
    if (M == 0) P = 100;
    else {
        double L = 60.0 * (double)R / (double)M;
        if (L <= 60) P = L; else P = std::min(100.0, 60.0 + std::log((double)R / (double)M));
    }
    char b[120]; std::snprintf(b, sizeof b, "valid: M=%lld reference R=%lld", M, R);
    finish(P, b);
}
