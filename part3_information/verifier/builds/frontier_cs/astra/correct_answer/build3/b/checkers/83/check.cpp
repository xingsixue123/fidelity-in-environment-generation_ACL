#include "common.hpp"
ld check(Reader& in,Reader& out,const char* ref) {
    int n=in.integer(1,1000000);
    vector<int> spf(n+1); iota(spf.begin(),spf.end(),0);
    for(int p=2;p*p<=n;++p) if(spf[p]==p)
        for(int j=p*p;j<=n;j+=p) if(spf[j]==j) spf[j]=p;
    vector<signed char> f(n+1); int sum=0,M=0;
    for(int i=1;i<=n;++i) {
        int v=out.integer(-1,1); need(v!=0); f[i]=v;
        if(i==1) need(v==1);
        else if(spf[i]!=i) need(v==f[spf[i]]*f[i/spf[i]]);
        sum+=v; M=max(M,abs(sum));
    }
    out.end(); Reader r(ref); ll R=r.integer(1,n); r.end(); return minimize(M,R);
}
