#include "common.hpp"
using namespace grading;
int main(int argc, char **argv) { return run(argc, argv, [](char **a) -> long double {
    Reader in(a[1]), out(a[2]);
    int n = in.integer(1, 1000000);
    vector<signed char> f(n+1);
    int sum = 0, M = 0;
    for (int i = 1; i <= n; ++i) {
        f[i] = out.integer(-1, 1); require(f[i] != 0);
        sum += f[i]; M = max(M, abs(sum));
    }
    out.end(); require(f[1] == 1);
    vector<int> spf(n+1);
    for (int i = 2; i <= n; ++i) if (spf[i] == 0) {
        spf[i] = i;
        if (1LL*i*i <= n) for (int j = i*i; j <= n; j += i)
            if (!spf[j]) spf[j] = i;
    }
    for (int i = 2; i <= n; ++i) require(f[i] == f[spf[i]] * f[i/spf[i]]);
    return minScore(M, 7);
}); }
