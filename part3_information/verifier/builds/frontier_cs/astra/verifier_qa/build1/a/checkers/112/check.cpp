#include "common.hpp"
int main(int argc,char **argv) { return run_checker(argc,argv,[](char **a) {
    long double ref;
    try {Reader r(a[3]);ref=r.real();if(!(ref>0))throw Invalid();}
    catch(...){throw GraderError("problem 112 requires a positive finite stored reference distance as the first reference token");}
    Reader in(a[1]),out(a[2]);int n=in.integer(2,1000);long double claimed=out.real();require(claimed>=0);
    vector<array<long double,3>> p(n);
    for(auto &v:p){long double r2=0;for(auto &x:v){x=out.real();require(fabsl(x)<=2);r2+=x*x;}require(r2<=1+1e-9L*max(1.0L,r2));}
    require(out.end());long double actual2=numeric_limits<long double>::infinity();
    for(int i=0;i<n;++i)for(int j=0;j<i;++j){long double d2=0;for(int t=0;t<3;++t){long double d=p[i][t]-p[j][t];d2+=d*d;}actual2=min(actual2,d2);}
    long double actual=sqrtl(actual2);require(fabsl(actual-claimed)<=1e-6L*max({1.0L,fabsl(actual),fabsl(claimed)}));
    return maximizing((double)claimed,(double)ref,(double)(60*claimed/ref));
}); }
