#include "common.hpp"

double check(Reader& in,Reader& out,Reader& ref) {
    int n=in.bounded(1,1000000); vector<signed char> f(n+1); int s=0,M=0;
    for(int i=1;i<=n;i++) {int v=out.bounded(-1,1);require(v!=0);f[i]=v;s+=v;M=max(M,abs(s));}
    out.eof();require(f[1]==1);vector<int> spf(n+1);
    for(int p=2;p<=n;p++) if(!spf[p]) {
        spf[p]=p;
        if(1LL*p*p<=n)for(int j=p*p;j<=n;j+=p)if(!spf[j])spf[j]=p;
    }
    for(int i=2;i<=n;i++)require(f[i]==f[spf[i]]*f[i/spf[i]]);
    return minimize(M,ref.real());
}
