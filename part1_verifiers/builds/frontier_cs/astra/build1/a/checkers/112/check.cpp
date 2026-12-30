#include "common.h"
int main(int argc,char** argv){return checker_main(argc,argv,[](char** a){
    Tokens in(a[1]),out(a[2]),ref(a[3],1024);int n=in.integer(2,1000);in.end();
    long double R=ref.real();require(R>0&&R<=2.000001L);ref.end();
    long double claim=out.real();require(claim>=0&&claim<=2.00001L);
    vector<array<long double,3>> p(n);
    for(auto& v:p){long double norm=0;for(auto& x:v){x=out.real();require(fabsl(x)<=1.00000001L);norm+=x*x;}require(norm<=1+1e-9L);}
    out.end();long double best=4.00001L;
    for(int i=0;i<n;i++)for(int j=0;j<i;j++){long double d=0;for(int c=0;c<3;c++){auto z=p[i][c]-p[j][c];d+=z*z;}best=min(best,d);}
    best=sqrtl(best);require(fabsl(best-claim)<=1e-6L*max({1.0L,fabsl(best),fabsl(claim)}));
    return maximizing(double(claim),double(R),double(60*claim/R));
});}
