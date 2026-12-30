#include "common.hpp"
int main(int argc, char** argv) {
    return checked_main(argc, argv, [](Reader& in, Reader& out, const char* ref) -> long double {
        int n=in.integer(1,10000000), universe=1;
        while (universe<=n) universe*=2;
        int required=sqrtl(n/2.L);
        while (2LL*(required+1)*(required+1)<=n) ++required;
        while (2LL*required*required>n) --required;
        int m=out.integer(required,n);
        require(1LL*m*(m-1)/2 <= universe-1);
        vector<int> a(m);
        for (int& v:a) v=out.integer(1,n);
        out.end();
        sort(a.begin(),a.end());
        require(adjacent_find(a.begin(),a.end())==a.end());
        vector<bool> seen(universe);
        for (int i=0;i<m;++i) for (int j=0;j<i;++j) {
            int x=a[i]^a[j]; require(!seen[x]); seen[x]=true;
        }
        Reader r(ref); int R=r.integer(1,n); r.end();
        return max_score(m,R);
    });
}
