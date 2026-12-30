#include "common.hpp"
using namespace grading;
int main(int argc, char **argv) { return run(argc, argv, [](char **a) -> long double {
    Reader in(a[1]), out(a[2]);
    int n = in.integer(1, 200000);
    long long x = in.integer(0, 1000000000);
    vector<long long> t(n), diff(n+1), tails;
    for (auto &v : t) v = in.integer(1, 1000000000);
    int claimed = out.integer(1, n);
    for (int k = 0; k < 10; ++k) {
        int l = out.integer(1, n) - 1, r = out.integer(l+1, n);
        long long d = out.integer(-x, x);
        diff[l] += d; diff[r] -= d;
    }
    out.end();
    long long add = 0;
    for (int i = 0; i < n; ++i) {
        add += diff[i]; long long v = t[i]+add;
        auto it = lower_bound(tails.begin(), tails.end(), v);
        if (it == tails.end()) tails.push_back(v); else *it = v;
    }
    int len = tails.size(); require(claimed == len);
    long double low = 100.L * len / n;
    return low <= 60 ? low : min(100.L, 60 + logl(len / (0.6L*n)));
}); }
