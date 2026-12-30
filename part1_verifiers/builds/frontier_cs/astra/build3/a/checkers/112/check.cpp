#include "common.hpp"
int main(int argc,char**argv){return checked(argc,argv,[](char**v)->long double{
    Reader in(v[1]),out(v[2]),ref(v[3]);int n=in.integer(2,1000);long double R=ref.real();need(R>0&&R<=2.00000001L);
    long double X=out.real();need(X>=0);vector<array<long double,3>>p(n);
    for(auto&a:p){long double s=0;for(auto&x:a){x=out.real();need(fabsl(x)<=2);s+=x*x;}need(s<=1+1e-9L);}
    out.end();long double dist=4;for(int i=0;i<n;i++)for(int j=0;j<i;j++){long double s=0;for(int t=0;t<3;t++){long double z=p[i][t]-p[j][t];s+=z*z;}dist=min(dist,s);}
    dist=sqrtl(dist);need(fabsl(X-dist)<=1e-6L*max({1.L,fabsl(X),dist}));
    long double low=60*X/R;return low<=60?low:min(100.L,60+logl(X/R));
});}
