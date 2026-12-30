#include "common.hpp"
double solve(Reader& in,Reader& out,Reader& ref) {
    int n=in.integer(1,200000); vector<int> a(n);
    for(int& v:a) v=in.integer(0,n-1);
    int m=in.integer(1,600000),rounds=out.integer(0,m);
    long long cost=0;
    for(int i=0;i<rounds;i++) {
        int x=in.integer(0,n-1),y=in.integer(0,n-1); swap(a[x],a[y]);
        int u=out.integer(0,n-1),v=out.integer(0,n-1); swap(a[u],a[v]);
        cost+=abs(u-v);
    }
    long long V=cost*rounds;
    require(out.integer(0,LLONG_MAX)==V); out.end();
    for(int i=0;i<n;i++) require(a[i]==i);
    if(V==0) return 100;
    double B=ref.real(),H=ref.real(); require(B>=H && H>=0);
    if(B==H) {
        if(V>H) return 0;
        return V==H ? 60 : min(100.0,60+log(H/V));
    }
    double low=60*max(0.0,(B-(double)V)/(B-H));
    return low<=60 ? low : (H>0 ? min(100.0,60+log(H/V)) : 0);
}
