#include "common.hpp"

double check(Reader& in,Reader& out,Reader& ref) {
    int n=in.bounded(1,10000000),cap=1;while(cap<=n)cap*=2;
    int minimum=(int)sqrt(n/2.0); while(2LL*(minimum+1)*(minimum+1)<=n)minimum++;while(2LL*minimum*minimum>n)minimum--;
    int m=out.bounded(minimum,n);require(1LL*m*(m-1)/2<cap);
    vector<int>a(m);vector<unsigned char>seen(cap);
    for(int& v:a){v=out.bounded(1,n);require(!seen[v]);seen[v]=1;}
    out.eof();fill(seen.begin(),seen.end(),0);
    for(int i=0;i<m;i++)for(int j=0;j<i;j++){int v=a[i]^a[j];require(!seen[v]);seen[v]=1;}
    return maximize(m,ref.real());
}
