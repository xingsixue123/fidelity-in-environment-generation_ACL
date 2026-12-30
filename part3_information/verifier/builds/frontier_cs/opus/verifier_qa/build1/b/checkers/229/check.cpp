// Problem 229: longest strictly increasing subsequence after ten range additions (maximize).
#include "common.h"
#include <algorithm>
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 3) envError("usage: check <input> <output> [reference]");
    TokenReader inr;
    inr.what = "input";
    if (!inr.open(argv[1])) envError("cannot open input");
    std::string t;
    auto rd = [&]() -> long long {
        if (!inr.next(t)) envError("input truncated");
        return std::atoll(t.c_str());
    };
    long long n = rd(), X = rd();
    if (n < 1 || n > 10000000 || X < 0) envError("bad n / x");
    std::vector<long long> a((size_t)n);
    for (long long i = 0; i < n; i++) a[(size_t)i] = rd();

    TokenReader out;
    out.what = "output";
    out.openOutput(argv[2]);
    long long claim = readInt(out, "LIS length");
    std::vector<long long> diff((size_t)n + 1, 0);
    for (int k = 1; k <= 10; k++) {
        std::string id = std::to_string(k);
        long long l = readInt(out, "l_" + id), r = readInt(out, "r_" + id), d = readInt(out, "d_" + id);
        if (l < 1 || l > r || r > n) reject("operation " + id + ": need 1 <= l <= r <= n");
        if (d < -X || d > X) reject("operation " + id + ": d = " + std::to_string(d) + " outside [-x, x]");
        diff[(size_t)(l - 1)] += d;
        diff[(size_t)r] -= d;
    }
    out.expectEnd();

    // Apply the operations (|values| <= 1e9 + 10 * 1e9, fits in 64 bits) and compute the strict LIS.
    std::vector<long long> tails;
    tails.reserve((size_t)n);
    long long acc = 0;
    for (long long i = 0; i < n; i++) {
        acc += diff[(size_t)i];
        long long v = a[(size_t)i] + acc;
        auto it = std::lower_bound(tails.begin(), tails.end(), v);
        if (it == tails.end()) tails.push_back(v);
        else *it = v;
    }
    long long len = (long long)tails.size();
    if (claim != len)
        reject("claimed LIS length " + std::to_string(claim) + " but the operations give " + std::to_string(len));

    double nd = (double)n;
    double P = logBand(100.0 * (double)len / nd, (double)len / (0.6 * nd));
    finish(P, "OK: LIS = " + std::to_string(len) + ", n = " + std::to_string(n));
}
