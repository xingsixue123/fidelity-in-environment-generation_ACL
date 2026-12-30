#include "common.hpp"
ld check(Reader& in,Reader& out,const char* ref) {
    int n=in.integer(1,200000); vector<int> a(n);
    for(int& x:a) x=in.integer(0,n-1);
    int m=in.integer(1,600000),rounds=out.integer(0,m); ll cost=0;
    for(int k=0;k<m;++k) {
        int x=in.integer(0,n-1),y=in.integer(0,n-1);
        if(k<rounds) {
            swap(a[x],a[y]); int u=out.integer(0,n-1),v=out.integer(0,n-1);
            swap(a[u],a[v]); cost+=abs(u-v);
        }
    }
    ll V=cost*rounds; need(out.integer(0,LLONG_MAX)==V); out.end();
    for(int i=0;i<n;++i) need(a[i]==i);
    if(V==0) return 100;
    Reader r(ref); ll B=r.integer(0),H=r.integer(0,B); r.end();
    if(B==H) return V<=H?(V==H?60:upper(ld(H)/V)):0;
    if(V>=H) return max(0.L,60.L*(B-V)/(B-H));
    return upper(ld(H)/V);
}
