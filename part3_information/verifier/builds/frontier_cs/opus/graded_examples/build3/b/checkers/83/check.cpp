// Checker for problem 83: completely multiplicative +-1 function with small
// maximal partial sum.
// usage: check <input> <output> <ref>
// ref file: one integer R (max |prefix sum| of the stored comparison function).
#include "chk.h"
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 4) reject("usage: check in out ref");
    std::vector<std::string> in = readAllTokens(argv[1], 4);
    long long n;
    if (in.empty() || !Reader::parseInt(in[0], n) || n < 1 || n > 100000000) reject("bad input");

    double Rv = 0;
    {
        std::vector<std::string> rf = readAllTokens(argv[3], 4);
        if (!rf.empty()) Reader::parseDouble(rf[0], Rv);
    }
    if (!(Rv > 0)) Rv = 7;  // value stored with the official test (n = 10^6)

    Reader out;
    if (!out.open(argv[2])) reject("cannot open output");
    std::vector<signed char> f((size_t)n + 1, 0);
    std::string s;
    for (long long i = 1; i <= n; i++) {
        if (!out.next(s, 8)) reject("fewer than n values");
        if (s == "1") f[(size_t)i] = 1;
        else if (s == "-1") f[(size_t)i] = -1;
        else reject("value is not 1 or -1");
    }
    if (!out.atEOF()) reject("extra data after n values");

    // complete multiplicativity: f(1)=1 and f(p*q)=f(p)f(q) via smallest prime factor
    if (f[1] != 1) reject("f(1) must be 1 for a completely multiplicative function");
    std::vector<int> spf((size_t)n + 1, 0);
    std::vector<int> primes;
    for (long long i = 2; i <= n; i++) {
        if (spf[(size_t)i] == 0) { spf[(size_t)i] = (int)i; primes.push_back((int)i); }
        for (int p : primes) {
            long long v = (long long)p * i;
            if (p > spf[(size_t)i] || v > n) break;
            spf[(size_t)v] = p;
        }
    }
    for (long long i = 2; i <= n; i++) {
        int p = spf[(size_t)i];
        if (p == i) continue;
        if (f[(size_t)i] != f[(size_t)p] * f[(size_t)(i / p)]) {
            char buf[128];
            std::snprintf(buf, sizeof buf, "not completely multiplicative at %lld", i);
            reject(buf);
        }
    }
    long long sum = 0, Mx = 0;
    for (long long i = 1; i <= n; i++) {
        sum += f[(size_t)i];
        Mx = std::max(Mx, sum < 0 ? -sum : sum);
    }
    double x = (double)Mx;
    double pts;
    if (Mx == 0) pts = 100.0;
    else {
        double L = 60.0 * Rv / x;
        pts = (L <= 60.0) ? L : upperMin(x, Rv);
    }
    char buf[128];
    std::snprintf(buf, sizeof buf, "valid: M=%lld R=%g", Mx, Rv);
    finish(pts, buf);
}
