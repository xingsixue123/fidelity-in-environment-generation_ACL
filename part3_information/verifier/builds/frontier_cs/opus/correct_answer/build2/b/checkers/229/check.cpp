// Checker for problem 229: LIS after ten range additions.
#include "checker_common.h"
using namespace chk;

static void run(const char* inP, const char* outP, const char*) {
    Reader in(inP);
    if (!in.ok()) finish(0, "cannot open input");
    long long n = needInt(in, "n"), x = needInt(in, "x");
    if (n < 1 || n > 10000000 || x < 0) finish(0, "bad input");
    std::vector<long long> t((size_t)n);
    for (long long i = 0; i < n; ++i) t[i] = needInt(in, "t_i");

    Reader out(outP);
    if (!out.ok()) reject("cannot open output");
    long long claim = needInt(out, "claimed LIS length");
    if (claim < 0 || claim > n) reject("claimed length out of range [0, n]");
    std::vector<long long> diff((size_t)n + 1, 0);
    for (int k = 0; k < 10; ++k) {
        long long l = needInt(out, "l"), r = needInt(out, "r"), d = needInt(out, "d");
        if (l < 1 || r > n || l > r) reject("operation " + std::to_string(k + 1) + ": need 1 <= l <= r <= n");
        if (d < -x || d > x) reject("operation " + std::to_string(k + 1) + ": |d| > x");
        diff[l - 1] += d;
        diff[r] -= d;
    }
    needEnd(out);

    // Apply and compute the strictly increasing LIS (O(n log n)).
    std::vector<long long> tails;
    tails.reserve(1024);
    long long run = 0;
    for (long long i = 0; i < n; ++i) {
        run += diff[i];
        long long v = t[i] + run;
        auto it = std::lower_bound(tails.begin(), tails.end(), v);
        if (it == tails.end()) tails.push_back(v);
        else *it = v;
    }
    long long actual = (long long)tails.size();
    if (claim > actual)
        reject("claimed length " + std::to_string(claim) + " exceeds the LIS " + std::to_string(actual) +
               " produced by the operations");

    double len = (double)claim;
    double L = 100.0 * len / (double)n;
    double P = bandScore(L, len / (0.6 * (double)n));
    char msg[200];
    std::snprintf(msg, sizeof msg, "OK claimed=%lld actualLIS=%lld n=%lld lowband=%.6f", claim, actual, n, L);
    finish(P, msg);
}
CHECKER_MAIN(run)
