#include "common.h"
int main(int argc,char** argv){return checker_main(argc,argv,[](char** a)->long double{
    Reader in(a[1]),out(a[2]),ref(a[3]);int n=in.integer(2,1000);long double R=ref.real();require(R>0);ref.end();
    long double X=out.real();require(X>=0);vector<array<long double,3>> p(n);
    for(auto& q:p){long double r2=0;for(auto& v:q){v=out.real();require(fabsl(v)<=1.000000002L);r2+=v*v;}require(r2<=1+1e-9L);}
    out.end();long double best=4.00000001L;
    for(int i=0;i<n;i++)for(int j=0;j<i;j++){long double d2=0;for(int c=0;c<3;c++){long double d=p[i][c]-p[j][c];d2+=d*d;}best=min(best,d2);}
    best=sqrtl(best);require(fabsl(X-best)<=1e-6L*max(1.L,max(X,best)));
    long double low=60*X/R;return low<=60?low:min(100.L,60+logl(X/R));
});}
