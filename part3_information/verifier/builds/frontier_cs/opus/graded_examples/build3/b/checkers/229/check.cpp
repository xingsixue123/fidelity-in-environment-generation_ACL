// Checker for problem 229: LIS after ten range additions.
// usage: check <input> <output> <ref>   (ref unused)
#include "chk.h"
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 3) reject("usage: check in out [ref]");
    Reader in;
    if (!in.open(argv[1])) reject("cannot open input");
    long long n, X;
    if (!in.readInt(n) || !in.readInt(X) || n < 1) reject("bad input");
    std::vector<long long> t((size_t)n + 2, 0);
    for (long long i = 1; i <= n; i++)
        if (!in.readInt(t[(size_t)i])) reject("bad input values");

    Reader out;
    if (!out.open(argv[2])) reject("cannot open output");
    long long claim;
    if (!out.readInt(claim)) reject("cannot read the LIS length");
    std::vector<long long> diff((size_t)n + 2, 0);
    for (int k = 0; k < 10; k++) {
        long long l, r, d;
        if (!out.readInt(l) || !out.readInt(r) || !out.readInt(d)) reject("fewer than 10 operations l r d");
        if (l < 1 || r > n || l > r) reject("invalid interval");
        if (d < -X || d > X) reject("|d| exceeds x");
        diff[(size_t)l] += d;
        diff[(size_t)r + 1] -= d;
    }
    if (!out.atEOF()) reject("extra data after 10 operations");

    // apply and compute strict LIS
    std::vector<long long> tails;
    tails.reserve((size_t)n);
    long long acc = 0;
    for (long long i = 1; i <= n; i++) {
        acc += diff[(size_t)i];
        long long v = t[(size_t)i] + acc;
        auto it = std::lower_bound(tails.begin(), tails.end(), v);
        if (it == tails.end()) tails.push_back(v);
        else *it = v;
    }
    long long lis = (long long)tails.size();
    if (claim != lis) {
        char buf[160];
        std::snprintf(buf, sizeof buf, "claimed length %lld differs from actual LIS %lld", claim, lis);
        reject(buf);
    }
    double len = (double)lis, a = 0.6 * (double)n;
    double L = 100.0 * len / (double)n;
    double pts = (L <= 60.0) ? std::max(0.0, L) : upperMax(len, a);
    char buf[128];
    std::snprintf(buf, sizeof buf, "valid: len=%lld n=%lld", lis, n);
    finish(pts, buf);
}
