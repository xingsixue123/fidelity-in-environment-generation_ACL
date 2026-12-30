// Problem 83: completely multiplicative +-1 function with small maximal |prefix sum| (minimize).
#include "common.h"
#include <algorithm>
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 3) envError("usage: check <input> <output> [reference]");
    std::vector<std::string> in = readAllTokens(argv[1], 1);
    if (in.empty()) envError("cannot read n");
    long long n = std::atoll(in[0].c_str());
    if (n < 1 || n > 50000000) envError("n out of range");

    // R: maximal |prefix sum| of the stored comparison function (owner: R = 7 for n = 10^6).
    // The reference file holds R; without it the stored value 7 is used.
    long long R = 7;
    if (argc >= 4) {
        std::vector<std::string> ref = readAllTokens(argv[3], 1);
        long long v;
        if (!ref.empty() && parseIntStrict(ref[0], v) == 1 && v > 0) R = v;
    }

    TokenReader out;
    out.what = "output";
    out.openOutput(argv[2]);
    std::vector<signed char> f((size_t)n + 1, 0);
    std::string t;
    for (long long i = 1; i <= n; i++) {
        if (!out.next(t)) reject("output ended after " + std::to_string(i - 1) + " of " + std::to_string(n) + " values");
        if (t == "1") f[(size_t)i] = 1;
        else if (t == "-1") f[(size_t)i] = -1;
        else {
            long long v;
            int st = parseIntStrict(t, v);
            if (st == 0) reject("malformed integer " + shown(t) + " for f(" + std::to_string(i) + ")");
            reject("f(" + std::to_string(i) + ") = " + shown(t) + " is not +1 or -1");
        }
    }
    out.expectEnd();

    if (f[1] != 1) reject("f(1) must be 1 for a completely multiplicative function with |f| = 1");
    // Smallest-prime-factor sieve; f(i) must equal f(p) * f(i/p) for every composite i.
    std::vector<int> spf((size_t)n + 1, 0);
    for (long long i = 2; i <= n; i++) {
        if (spf[(size_t)i] == 0) {
            for (long long j = i; j <= n; j += i)
                if (spf[(size_t)j] == 0) spf[(size_t)j] = (int)i;
        }
        long long p = spf[(size_t)i];
        if (p != i && f[(size_t)i] != f[(size_t)p] * f[(size_t)(i / p)])
            reject("not completely multiplicative: f(" + std::to_string(i) + ") != f(" + std::to_string(p) + ") * f(" +
                   std::to_string(i / p) + ")");
    }

    long long sum = 0, M = 0;
    for (long long i = 1; i <= n; i++) {
        sum += f[(size_t)i];
        M = std::max(M, sum < 0 ? -sum : sum);
    }
    double x = (double)M, P;
    if (M == 0) P = 100.0;  // impossible (f(1) = 1), kept for the formula
    else P = logBand(60.0 * (double)R / x, (double)R / x);
    finish(P, "OK: M = " + std::to_string(M) + ", R = " + std::to_string(R));
}
