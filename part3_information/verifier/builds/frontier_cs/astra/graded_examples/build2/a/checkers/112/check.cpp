#include "common.h"
int main(int argc,char**argv){return guarded(argc,argv,[](char**a)->long double{
 Reader in(a[1]),out(a[2]),ref(a[3]);int n=in.integer(2,1000);long double R=ref.real();require(R>0);long double claim=out.real();require(claim>=0);vector<array<long double,3>> p(n);
 for(auto &v:p){long double sq=0;for(auto &x:v){x=out.real();require(fabsl(x)<=1.00000001L);sq+=x*x;}require(sq<=1+1e-9L);}
 out.end();long double mind=4;for(int i=0;i<n;i++)for(int j=0;j<i;j++){long double d=0;for(int z=0;z<3;z++)d+=(p[i][z]-p[j][z])*(p[i][z]-p[j][z]);mind=min(mind,d);}mind=sqrtl(mind);
 require(fabsl(mind-claim)<=1e-6L*max({1.L,fabsl(mind),fabsl(claim)}));long double low=60*claim/R;return low<=60?low:min(100.L,60+logl(claim/R));
 });}
