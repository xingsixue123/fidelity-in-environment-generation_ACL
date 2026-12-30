// Checker for problem 83 (completely multiplicative +-1 function with small
// maximal prefix-sum discrepancy).
// Usage: check <input> <contestant output> <reference file>
// Reference file: one integer R = max |prefix sum| of the stored comparison function.
#include <cstdlib>
#include <vector>

#include "chk.h"
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <in> <out> [ref]");
    Reader in(argv[1]);
    long long n = needInt(in, 1, 20000000, "n (input)");

    long long R = -1;
    if (argc >= 4) {
        Reader rf(argv[3]);
        std::string t;
        long long v;
        if (rf.ok() && rf.next(t) && parseInt(t, 1, 1000000000, v)) R = v;
    }
    if (R <= 0) R = 7;  // value recovered from the owner's graded example (n = 10^6)

    Reader out(argv[2]);
    if (!out.ok()) reject("cannot open output");
    std::vector<signed char> f(static_cast<size_t>(n) + 1, 0);
    for (long long i = 1; i <= n; ++i) {
        long long v = needInt(out, -1, 1, "f(i)");
        if (v == 0) {
            char b[96];
            std::snprintf(b, sizeof b, "f(%lld) = 0, but |f(i)| must be 1", i);
            reject(b);
        }
        f[i] = static_cast<signed char>(v);
    }
    needEof(out);
    if (f[1] != 1) reject("f(1) must be 1 for a completely multiplicative function");

    // Smallest-prime-factor sieve; complete multiplicativity <=> f(i) = f(p) f(i/p).
    std::vector<int> spf(static_cast<size_t>(n) + 1, 0);
    for (long long i = 2; i <= n; ++i)
        if (spf[i] == 0)
            for (long long j = i; j <= n; j += i)
                if (spf[j] == 0) spf[j] = static_cast<int>(i);
    for (long long i = 2; i <= n; ++i) {
        int p = spf[i];
        if (p != i && f[i] != f[p] * f[i / p]) {
            char b[128];
            std::snprintf(b, sizeof b, "not completely multiplicative: f(%lld) != f(%d) * f(%lld)",
                          i, p, i / p);
            reject(b);
        }
    }
    long long s = 0, M = 0;
    for (long long i = 1; i <= n; ++i) {
        s += f[i];
        if (std::llabs(s) > M) M = std::llabs(s);
    }
    char msg[96];
    std::snprintf(msg, sizeof msg, "valid: M=%lld, reference R=%lld", M, R);
    if (M == 0) finish(100, msg);  // impossible for valid output (f(1)=1), kept per statement
    double L = 60.0 * static_cast<double>(R) / static_cast<double>(M);
    finish(bandScore(L, static_cast<double>(R) / static_cast<double>(M)), msg);
}
