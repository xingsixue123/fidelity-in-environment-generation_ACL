#include "common.hpp"
int main(int argc,char**argv){return run_checker(argc,argv,[](char**a){
    Reader in(a[1]),out(a[2]),ref(a[3]);int n=in.integer(2,1000);in.end();long double R=ref.real();require(R>0);ref.end();
    long double claimed=out.real();require(claimed>=0);vector<array<long double,3>>p(n);
    for(auto&v:p){long double norm=0;for(auto&c:v){c=out.real();require(fabsl(c)<=1.000000002L);norm+=c*c;}require(norm-1<=1e-9L*max(1.L,norm));}out.end();
    long double best=4.00000001L;for(int i=0;i<n;++i)for(int j=0;j<i;++j){long double d=0;for(int h=0;h<3;++h){long double x=p[i][h]-p[j][h];d+=x*x;}best=min(best,d);}
    long double actual=sqrtl(best);require(fabsl(actual-claimed)<=1e-6L*max({1.L,fabsl(actual),fabsl(claimed)}));
    return maximize_score(claimed,R,60*claimed/R);
});}
