// Problem 229: LIS after ten range additions; the claimed length must equal the true LIS.
#include "common.h"
using namespace cc;

void run(const char* inPath, const char* outPath, const char*) {
    Input in(inPath);
    long long n = in.ll(), X = in.ll();
    std::vector<long long> t((size_t)n);
    for (auto& v : t) v = in.ll();
    Reader R;
    if (!R.open(outPath)) invalid("cannot open output");
    long long claim;
    if (!rd_int(R, claim)) invalid("bad first token (LIS length)");
    std::vector<long long> diff((size_t)n + 2, 0);
    for (int op = 0; op < 10; op++) {
        long long l, r, d;
        if (!rd_int(R, l) || !rd_int(R, r) || !rd_int(R, d)) invalid("fewer than ten well-formed operations");
        if (l < 1 || r > n || l > r) invalid("bad interval");
        if (d < -X || d > X) invalid("|d| exceeds x");
        diff[l] += d;
        diff[r + 1] -= d;
    }
    if (!R.rest_blank()) invalid("extra content after the ten operations");
    long long run_ = 0;
    std::vector<long long> tails;     // strictly increasing LIS
    for (long long i = 1; i <= n; i++) {
        run_ += diff[i];
        long long v = t[i - 1] + run_;
        auto it = std::lower_bound(tails.begin(), tails.end(), v);
        if (it == tails.end()) tails.push_back(v); else *it = v;
    }
    long long len = (long long)tails.size();
    printf("claimed=%lld actual=%lld n=%lld\n", claim, len, n);
    if (claim != len) invalid("claimed length differs from the actual LIS");
    double Plow = 100.0 * (double)len / (double)n;
    double P;
    if (Plow <= 60.0) P = std::max(0.0, Plow);
    else P = std::min(100.0, 60.0 + ln_((double)len / (0.6 * (double)n)));
    done(P);
}
