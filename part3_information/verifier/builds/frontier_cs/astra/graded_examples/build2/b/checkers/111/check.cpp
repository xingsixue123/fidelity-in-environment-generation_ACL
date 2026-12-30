#include "common.hpp"
double solve(Reader& in,Reader& out,Reader& ref) {
    int n=in.integer(1,10000000),universe=1;
    while(universe<=n) universe*=2;
    int m=out.integer(0,n);
    require(m>=(int)sqrt(n/2.0));
    require(1LL*m*(m-1)/2<=universe-1);
    vector<int> a(m);
    for(int& x:a) x=out.integer(1,n);
    out.end(); sort(a.begin(),a.end());
    for(int i=1;i<m;i++) require(a[i]!=a[i-1]);
    vector<unsigned char> used(universe);
    for(int i=0;i<m;i++) for(int j=0;j<i;j++) {
        int x=a[i]^a[j]; require(!used[x]); used[x]=1;
    }
    return maximize(m,ref.integer(1,n));
}
