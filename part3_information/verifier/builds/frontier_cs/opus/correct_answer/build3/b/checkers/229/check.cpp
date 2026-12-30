// Checker for problem 229 (LIS after ten range additions).
// Usage: check <input> <contestant output> <reference (unused)>
#include "cklib.h"
#include <vector>
using namespace ck;

int main(int argc, char** argv) {
    if (argc < 3) judgeError("usage: check in out [ref]");
    Reader in(argv[1]);
    if (!in.ok()) judgeError("cannot open input");
    long long n = inInt(in, "n"), x = inInt(in, "x");
    if (n < 1 || n > 10000000 || x < 0) judgeError("bad n/x");
    std::vector<long long> t(n + 2, 0);
    for (long long i = 1; i <= n; ++i) t[i] = inInt(in, "t_i");

    Reader out(argv[2]);
    if (!out.ok()) reject("cannot open contestant output");
    long long claim = needInt(out, 0, n, "claimed LIS length (first line)");
    std::vector<long long> diff(n + 2, 0);
    for (int k = 0; k < 10; ++k) {
        long long l = needInt(out, 1, n, "l");
        long long r = needInt(out, 1, n, "r");
        if (l > r) reject("operation " + std::to_string(k + 1) + ": l > r");
        long long d = needInt(out, -x, x, "d (must satisfy -x <= d <= x)");
        diff[l] += d;
        diff[r + 1] -= d;
    }
    needEOF(out);

    // Apply and compute the strictly increasing LIS in O(n log n).
    std::vector<long long> tails;
    tails.reserve(1024);
    long long acc = 0;
    for (long long i = 1; i <= n; ++i) {
        acc += diff[i];
        long long v = t[i] + acc;
        auto it = std::lower_bound(tails.begin(), tails.end(), v);
        if (it == tails.end()) tails.push_back(v); else *it = v;
    }
    long long len = (long long)tails.size();
    if (claim != len)
        reject("claimed LIS length " + std::to_string(claim) + " but the ten operations give LIS " + std::to_string(len));

    // Scoring: P_low = 100*len/n ; if > 60, P = min(100, 60 + ln(len / (0.6 n))).
    double plow = 100.0 * (double)len / (double)n;
    double P;
    if (plow <= 60.0) P = std::max(0.0, plow);
    else P = upperBand((double)len / (0.6 * (double)n));
    finish(P, "OK len=" + std::to_string(len) + " n=" + std::to_string(n));
}
