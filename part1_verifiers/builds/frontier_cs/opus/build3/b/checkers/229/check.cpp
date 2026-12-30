// Checker for problem 229: LIS after exactly ten range additions.
#include "checklib.h"
#include <vector>
#include <algorithm>
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <input> <output> [reference]");
    Reader in; if (!in.open(argv[1], false)) finish(0, "INTERNAL ERROR: cannot open input");
    in.isOutput = false;
    long long n = in.readInt(1, 1000000, "n");
    long long X = in.readInt(0, 4000000000000000000LL, "x");
    std::vector<long long> t(n);
    for (long long i = 0; i < n; ++i) t[i] = in.readInt(-4000000000000000000LL, 4000000000000000000LL, "t_i");

    Reader out; if (!out.open(argv[2], true)) invalid("cannot open contestant output");
    long long claimed = out.readInt(INT64_MIN, INT64_MAX, "claimed LIS length");
    std::vector<long long> diff(n + 1, 0);
    for (int k = 0; k < 10; ++k) {
        long long l = out.readInt(1, n, "l");
        long long r = out.readInt(1, n, "r");
        if (l > r) invalid(fmt("operation %d: l=%lld > r=%lld", k + 1, l, r));
        long long d = out.readInt(-X, X, "d");
        diff[l - 1] += d; diff[r] -= d;    // |sum| <= 10 * 4e18 is never reached: |t|,|x| are <= 1e9 in practice
    }
    out.expectEof();

    // Apply, then strict LIS by patience sorting (lower_bound => strictly increasing).
    long long run = 0;
    std::vector<long long> tails; tails.reserve(n);
    for (long long i = 0; i < n; ++i) {
        run += diff[i];
        long long v = t[i] + run;
        auto it = std::lower_bound(tails.begin(), tails.end(), v);
        if (it == tails.end()) tails.push_back(v); else *it = v;
    }
    long long len = (long long)tails.size();
    if (claimed != len)
        invalid(fmt("claimed LIS length %lld differs from the actual LIS length %lld of the modified sequence", claimed, len));

    double Plow = 100.0 * (double)len / (double)n;
    double P = bandScore(Plow, (double)len / (0.6 * (double)n));
    finish(P, fmt("OK len=%lld n=%lld", len, n));
}
