// Problem 229: LIS after exactly ten range additions.
#include "common.h"
using namespace std;

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    FileTokens in;
    long long n, x;
    if (!in.load(argv[1]) || !in.ll(n) || !in.ll(x) || n < 1 || x < 0) finish(0, "bad input file");
    vector<long long> t((size_t)n);
    for (auto& v : t)
        if (!in.ll(v)) finish(0, "bad input file");
    Out out(argv[2]);
    if (!out.f) invalid("cannot open output");
    long long claimed;
    if (!out.nextInt(claimed)) invalid("bad first line");
    vector<long long> diff((size_t)n + 2, 0);
    for (int k = 0; k < 10; k++) {
        long long l, r, d;
        if (!out.nextInt(l) || !out.nextInt(r) || !out.nextInt(d)) invalid("fewer than ten well-formed operations");
        if (l < 1 || r < l || r > n) invalid("bad interval");
        if (d < -x || d > x) invalid("d out of range");
        diff[(size_t)l] += d;
        diff[(size_t)r + 1] -= d;
    }
    if (!out.onlyWhitespaceLeft()) invalid("trailing content after the tenth operation");
    vector<long long> tails;
    tails.reserve((size_t)n);
    long long cur = 0;
    for (long long i = 1; i <= n; i++) {
        cur += diff[(size_t)i];
        long long v = t[(size_t)i - 1] + cur;
        auto it = lower_bound(tails.begin(), tails.end(), v);   // strictly increasing
        if (it == tails.end()) tails.push_back(v);
        else *it = v;
    }
    long long len = (long long)tails.size();
    if (claimed != len) invalid("claimed length differs from the true LIS");
    double P_low = 100.0 * (double)len / (double)n;
    double P;
    if (P_low <= 60.0) P = max(0.0, P_low);
    else P = min(100.0, 60.0 + log((double)len / (0.6 * (double)n)));
    char msg[200];
    snprintf(msg, sizeof msg, "valid LIS=%lld n=%lld", len, n);
    finish(P, msg);
}
