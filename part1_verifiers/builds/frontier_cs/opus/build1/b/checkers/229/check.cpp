// Checker for problem 229: LIS after 10 range additions.
#include "common.h"
#include <algorithm>
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 3) zero("usage: check <in> <out> [ref]");
    long long n, x;
    std::vector<long long> t;
    {
        Reader in(argv[1]);
        if (!in.readInt(n, 1, 1000000) || !in.readInt(x, 0, 2000000000LL)) zero("bad input");
        t.resize(n);
        for (long long i = 0; i < n; i++)
            if (!in.readInt(t[i], LLONG_MIN / 4, LLONG_MAX / 4)) zero("bad input");
    }
    Reader out(argv[2]);
    if (!out.opened()) zero("cannot open output");
    long long claim;
    if (!out.readInt(claim)) zero("missing / invalid claimed length");
    std::vector<long long> diff(n + 1, 0);
    for (int k = 0; k < 10; k++) {
        long long l, r, d;
        if (!out.readInt(l, 1, n) || !out.readInt(r, 1, n) || !out.readInt(d, -x, x)) {
            char m[100];
            snprintf(m, sizeof m, "operation %d missing or out of range", k + 1);
            zero(m);
        }
        if (l > r) zero("l > r");
        diff[l - 1] += d;
        diff[r] -= d;
    }
    long long acc = 0;
    std::vector<long long> tails;
    tails.reserve(n);
    for (long long i = 0; i < n; i++) {
        acc += diff[i];
        long long v = t[i] + acc;
        auto it = std::lower_bound(tails.begin(), tails.end(), v);  // strict LIS
        if (it == tails.end()) tails.push_back(v);
        else *it = v;
    }
    long long len = (long long)tails.size();
    if (claim != len) {
        char m[200];
        snprintf(m, sizeof m, "claimed length %lld differs from actual LIS %lld", claim, len);
        zero(m);
    }
    double Plow = 100.0 * (double)len / (double)n;
    double P;
    if (Plow <= 60.0) P = std::max(0.0, Plow);
    else P = std::min(100.0, 60.0 + std::log((double)len / (0.6 * (double)n)));
    char m[200];
    snprintf(m, sizeof m, "OK len=%lld n=%lld", len, n);
    finish(P, m);
}
