#include "common.h"
int main(int argc,char** argv) { return checked_main(argc,argv,[](Reader& in,Reader& out,const char* path) -> long double {
    int n=in.integer(1,200000);vector<int> a(n);
    for(int& x:a)x=in.integer(0,n-1);
    int m=in.integer(1,600000),rounds=out.integer(0,m);long long distance=0;
    for(int i=0;i<rounds;++i) {
        int x=in.integer(0,n-1),y=in.integer(0,n-1);swap(a[x],a[y]);
        int u=out.integer(0,n-1),v=out.integer(0,n-1);swap(a[u],a[v]);distance+=abs(u-v);
    }
    long long value=distance*rounds;
    require(out.integer(0,LLONG_MAX)==value);out.finish();
    for(int i=0;i<n;++i)require(a[i]==i);
    if(value==0)return 100;
    Reader ref(path);long long b=ref.integer(0,LLONG_MAX),h=ref.integer(0,LLONG_MAX);ref.finish();
    require(b>=h);
    if(b==h) return h==0 ? 0 : min_score(value,h);
    long double low=60.L*max(0.L,((long double)b-value)/(b-h));
    if(low<=60)return low;
    return h>0 ? upper_score((long double)h/value) : 0;
}); }
