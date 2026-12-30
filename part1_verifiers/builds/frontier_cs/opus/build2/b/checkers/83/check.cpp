// Checker for problem 83: completely multiplicative f with |f(i)|=1,
// minimise M = max_{1<=k<=n} |sum_{i<=k} f(i)|.
// Usage: check <input> <contestant output> <reference file>
#include "tok.h"
#include <vector>
#include <algorithm>

// Fallback comparison value if the reference file is missing/unreadable
// (equals the value stored in ref/1.ref for the official n = 10^6 test).
static const long long DEFAULT_R = 5;
static long long builtinR(long long n) { return n == 1000000 ? DEFAULT_R : 0; }

int main(int argc, char** argv) {
    if (argc < 3) chk::invalid("usage: check <in> <out> [<ref>]");

    // ---- input ----
    chk::Reader in;
    if (!in.open(argv[1])) chk::invalid("cannot open input");
    long long n;
    if (!in.readInt(n, 1, 20000000)) chk::invalid("bad input n");

    // ---- reference ----
    long long R = -1;
    if (argc >= 4) {
        chk::Reader rf;
        if (rf.open(argv[3])) {
            long long v;
            if (rf.readInt(v, 1, 1000000000LL)) R = v;
        }
    }
    if (R <= 0) {
        // no usable reference: fall back to the built-in value for n=10^6
        R = builtinR(n);
        if (R <= 0) chk::invalid("no reference value available");
    }

    // ---- contestant output ----
    chk::Reader out;
    if (!out.open(argv[2])) chk::invalid("cannot open contestant output");
    std::vector<signed char> f(n + 1, 0);
    std::string tok;
    for (long long i = 1; i <= n; i++) {
        if (!out.next(tok)) {
            char msg[128];
            snprintf(msg, sizeof msg, "expected %lld values, got only %lld (or token too long)", n, i - 1);
            chk::invalid(msg);
        }
        long long v;
        if (!chk::Reader::parseInt(tok, v) || (v != 1 && v != -1)) {
            char msg[160];
            snprintf(msg, sizeof msg, "f(%lld) is not 1 or -1 (token '%.40s')", i, tok.c_str());
            chk::invalid(msg);
        }
        f[i] = (signed char)v;
    }
    if (out.hasMore()) chk::invalid("extra tokens after the n values");

    // ---- complete multiplicativity ----
    if (f[1] != 1) chk::invalid("f(1) must be 1 for a completely multiplicative function");
    {
        std::vector<int> spf(n + 1, 0);
        for (long long i = 2; i <= n; i++) {
            if (spf[i] == 0) {
                for (long long j = i; j <= n; j += i)
                    if (spf[j] == 0) spf[j] = (int)i;
            }
        }
        for (long long i = 2; i <= n; i++) {
            long long p = spf[i];
            if (p == i) continue;  // prime: free choice
            if (f[i] != f[p] * f[i / p]) {
                char msg[160];
                snprintf(msg, sizeof msg, "not completely multiplicative: f(%lld)=%d but f(%lld)*f(%lld)=%d",
                         i, (int)f[i], p, i / p, (int)(f[p] * f[i / p]));
                chk::invalid(msg);
            }
        }
    }

    // ---- objective ----
    long long s = 0, M = 0;
    for (long long i = 1; i <= n; i++) {
        s += f[i];
        long long a = s < 0 ? -s : s;
        if (a > M) M = a;
    }
    printf("n=%lld M=%lld R=%lld\n", n, M, R);
    if (M == 0) chk::finish(100.0, "M=0");  // unreachable for valid output (|f(1)|=1)
    double L = 60.0 * (double)R / (double)M;
    double P = chk::bandScore(L, (double)R / (double)M);
    chk::finish(P);
}
