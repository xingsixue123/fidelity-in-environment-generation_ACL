#include "common.h"
int main(int argc, char **argv) {
    return run_checker(argc, argv, [](char **a) -> long double {
        Reader in(a[1]),out(a[2]); int n=in.integer(1,10000000);
        int m=out.integer(0,n),minimum=sqrtl(n/2.L);
        while(2LL*(minimum+1)*(minimum+1)<=n) ++minimum;
        while(2LL*minimum*minimum>n) --minimum;
        require(m>=minimum);
        int universe=1; while(universe<=n) universe*=2;
        require(1LL*m*(m-1)/2<=universe-1);
        vector<unsigned char> seen(universe);
        vector<int> v(m);
        for(int &x:v) {x=out.integer(1,n);require(!seen[x]);seen[x]=1;}
        out.end(); fill(seen.begin(),seen.end(),0);
        for(int i=0;i<m;++i) for(int j=0;j<i;++j) {
            int x=v[i]^v[j]; require(!seen[x]); seen[x]=1;
        }
        Reader ref(a[3]); int R=ref.integer(1,n);
        return max_score(m,R);
    });
}
