#include "common.hpp"
using namespace checker;
int main(int argc, char** argv) {
    return run(argc, argv, [](ifstream& in, Output& out, ifstream& ref) -> long double {
        int n,m;
        require(bool(in >> n) && n >= 1 && n <= 200000);
        vector<int> a(n);
        for (int& x : a) require(bool(in >> x) && x >= 0 && x < n);
        require(bool(in >> m) && m >= 1 && m <= 600000);
        int rounds=out.integer(0,m);
        long long distance=0;
        for (int i=0; i<rounds; ++i) {
            int x,y;
            require(bool(in >> x >> y) && x >= 0 && x < n && y >= 0 && y < n);
            swap(a[x],a[y]);
            int u=out.integer(0,n-1), v=out.integer(0,n-1);
            swap(a[u],a[v]);
            distance+=abs(u-v);
        }
        long long cost=distance*rounds; // At most 600000^2 * 199999 < 2^63.
        require(out.integer(0,LLONG_MAX) == cost);
        out.finish();
        for (int i=0; i<n; ++i) require(a[i] == i);
        long double baseline=reference(ref), target=reference(ref);
        require(target > 0 && baseline > target);
        if (cost == 0) return 100;
        long double low=60*max(0.0L,(baseline-cost)/(baseline-target));
        return lowerBand(low,target/cost);
    });
}
