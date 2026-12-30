#include "common.hpp"
using namespace grading;
int main(int argc, char **argv) { return run(argc, argv, [](char **a) -> long double {
    Reader in(a[1]), out(a[2]);
    int n = in.integer(1, 200000);
    vector<int> s(n);
    for (int &x : s) x = in.integer(0, n-1);
    int m = in.integer(1, 600000), rounds = out.integer(0, m);
    long long cost = 0;
    for (int k = 0; k < rounds; ++k) {
        int x = in.integer(0, n-1), y = in.integer(0, n-1);
        swap(s[x], s[y]);
        int u = out.integer(0, n-1), v = out.integer(0, n-1);
        swap(s[u], s[v]); cost += abs(u-v);
    }
    long long claimed = out.integer(0, LLONG_MAX); out.end();
    long long V = rounds * cost; require(claimed == V);
    for (int i = 0; i < n; ++i) require(s[i] == i);
    if (V == 0) return 100;
    constexpr long double B = 3300000000000000.L, H = 10000000000000.L;
    long double low = 60 * max(0.L, (B-V)/(B-H));
    return low <= 60 ? low : min(100.L, 60 + logl(H/V));
}); }
