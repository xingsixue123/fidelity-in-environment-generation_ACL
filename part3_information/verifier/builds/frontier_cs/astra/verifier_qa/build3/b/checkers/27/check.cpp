#include "common.hpp"
using namespace grading;
int main(int argc, char** argv) { return run(argc, argv, [](istream& in, Output& out, const char*) -> long double {
    int n, m;
    require(bool(in >> n >> m) && n > 0 && m > 0 && 1LL*n*m <= 100000);
    int k = out.integer(0, n*m);
    // Store lists along the long dimension; pairs use the short dimension.
    int small = min(n,m), large = max(n,m);
    vector<vector<int>> groups(large);
    vector<unsigned char> cells(n*m);
    for (int i=0; i<k; ++i) {
        int r = out.integer(1,n)-1, c = out.integer(1,m)-1;
        require(!cells[r*m+c]); cells[r*m+c] = 1;
        groups[n<=m ? c : r].push_back(n<=m ? r : c);
    }
    out.finish();
    vector<unsigned char> seen(small*small);
    for (auto& g : groups) {
        sort(g.begin(), g.end());
        for (size_t i=0; i<g.size(); ++i) for (size_t j=0; j<i; ++j) {
            int key = g[j]*small+g[i];
            require(!seen[key]); seen[key] = 1;
        }
    }
    // Integer square roots avoid floor errors at exact-square boundaries.
    auto isqrt = [](long long x) {
        long long r = sqrtl(x);
        while ((r+1)*(r+1)<=x) ++r;
        while (r*r>x) --r;
        return r;
    };
    long long u = min({isqrt(1LL*n*n*m)+m, isqrt(1LL*m*m*n)+n, 1LL*n*m});
    if (10LL*k <= 9*u) return 100.L*k/(1.5L*u);
    return min(100.L, 60+logl(k/(0.9L*u)));
}); }
