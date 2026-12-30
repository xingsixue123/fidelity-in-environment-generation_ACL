#include "common.hpp"
using namespace checker;
int main(int argc, char** argv) {
    return run(argc, argv, [](ifstream& in, Output& out, ifstream& ref) -> long double {
        int n;
        require(bool(in >> n) && n >= 1 && n <= 10000000);
        int m=out.integer(0,n), universe=1;
        while (universe <= n) universe*=2;
        require(1LL*m*(m-1)/2 <= universe-1);
        vector<int> a(m);
        for (int& x : a) x=out.integer(1,n);
        out.finish();
        sort(a.begin(),a.end());
        require(adjacent_find(a.begin(),a.end()) == a.end());
        vector<uint64_t> used((universe+63)/64,0);
        for (int i=0; i<m; ++i) for (int j=0; j<i; ++j) {
            int x=a[i]^a[j];
            uint64_t bit=1ULL<<(x%64);
            require(!(used[x/64]&bit));
            used[x/64]|=bit;
        }
        return maximize(m,reference(ref));
    });
}
