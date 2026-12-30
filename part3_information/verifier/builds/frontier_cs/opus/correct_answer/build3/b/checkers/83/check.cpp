// Checker for problem 83 (completely multiplicative +-1 function with small prefix sums).
// Usage: check <input> <contestant output> <reference>
// Reference file: "R <max |prefix sum| of the stored comparison function>".
#include "cklib.h"
#include <vector>
using namespace ck;

int main(int argc, char** argv) {
    if (argc < 3) judgeError("usage: check in out ref");
    Reader in(argv[1]);
    if (!in.ok()) judgeError("cannot open input");
    long long n = inInt(in, "n");
    if (n < 1 || n > 50000000) judgeError("bad n");
    long long R = 0;
    {
        std::string v;
        if (argc >= 4 && refLookup(argv[3], "R", v)) {
            if (!parseInt(v, 1, n, R)) judgeError("bad R in reference file");
        } else judgeError("reference file missing R");
    }

    Reader out(argv[2]);
    if (!out.ok()) reject("cannot open contestant output");
    std::vector<signed char> f(n + 1, 0);
    for (long long i = 1; i <= n; ++i) {
        long long v = needInt(out, -1, 1, "f(i)");
        if (v == 0) reject("f(" + std::to_string(i) + ") = 0, but |f(i)| must be 1");
        f[i] = (signed char)v;
    }
    needEOF(out);
    if (f[1] != 1) reject("f(1) must be 1 for a completely multiplicative function (f(1)=f(1)^2)");

    // Smallest prime factor sieve; f(i) must equal f(p) * f(i/p).
    std::vector<int> spf(n + 1, 0);
    for (long long i = 2; i <= n; ++i) {
        if (spf[i] == 0) {
            for (long long j = i; j <= n; j += i) if (spf[j] == 0) spf[j] = (int)i;
        }
        long long p = spf[i];
        if (p != i && f[i] != f[p] * f[i / p])
            reject("f(" + std::to_string(i) + ") != f(" + std::to_string(p) + ") * f(" + std::to_string(i / p) + ")");
    }
    long long s = 0, M = 0;
    for (long long i = 1; i <= n; ++i) { s += f[i]; if (std::llabs(s) > M) M = std::llabs(s); }

    double x = (double)M;               // M >= 1 always (prefix of length 1 is f(1) = 1)
    double L = 60.0 * (double)R / x;
    double P = (L <= 60.0) ? L : upperBand((double)R / x);
    finish(P, "OK M=" + std::to_string(M) + " R=" + std::to_string(R));
}
