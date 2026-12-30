// Checker for problem 229 (LIS after ten range additions).
// Usage: check <input> <contestant output> [reference file (unused)]
// Output: claimed length, then exactly 10 lines "l r d".  The operations are
// applied, the strict LIS is recomputed, and the claim must equal it.
#include <algorithm>
#include <cmath>
#include <vector>

#include "chk.h"
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <in> <out> [ref]");
    Reader in(argv[1]);
    long long n = needInt(in, 1, 10000000, "n (input)");
    long long x = needInt(in, 0, 2000000000LL, "x (input)");
    std::vector<long long> t(static_cast<size_t>(n));
    for (auto& v : t) v = needInt(in, -4000000000LL, 4000000000LL, "t_i (input)");

    Reader out(argv[2]);
    if (!out.ok()) reject("cannot open output");
    long long claim = needInt(out, 0, n, "claimed LIS length");
    std::vector<long long> diff(static_cast<size_t>(n) + 2, 0);
    for (int k = 0; k < 10; ++k) {
        long long l = needInt(out, 1, n, "l");
        long long r = needInt(out, 1, n, "r");
        long long d = needInt(out, -x, x, "d");
        if (l > r) reject("operation with l > r");
        diff[l] += d;
        diff[r + 1] -= d;
    }
    needEof(out);

    std::vector<long long> tails;
    tails.reserve(static_cast<size_t>(n));
    long long cur = 0;
    for (long long i = 0; i < n; ++i) {
        cur += diff[i + 1];
        long long v = t[i] + cur;
        auto it = std::lower_bound(tails.begin(), tails.end(), v);  // strict increase
        if (it == tails.end())
            tails.push_back(v);
        else
            *it = v;
    }
    long long len = static_cast<long long>(tails.size());
    if (claim != len) {
        char b[160];
        std::snprintf(b, sizeof b, "claimed length %lld but the operations give LIS %lld", claim,
                      len);
        reject(b);
    }
    double dn = static_cast<double>(n), dl = static_cast<double>(len);
    double L = 100.0 * dl / dn;
    char msg[128];
    std::snprintf(msg, sizeof msg, "valid: LIS=%lld, n=%lld", len, n);
    finish(len > 0 ? bandScore(L, dl / (0.6 * dn)) : 0.0, msg);
}
