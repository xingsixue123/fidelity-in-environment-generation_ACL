#include "common.hpp"
double check(const char *ip,const char *op,const char *rp) {
    long double ref;
    try {Reader r(rp);ref=r.real();require(ref>0);}catch(const Invalid&){throw GraderError{"problem 112 requires the positive first value of its stored reference output"};}
    Reader in(ip),out(op);int n=in.integer(2,1000);long double claimed=out.real();require(claimed>=0&&claimed<=3);
    vector<array<long double,3>>p(n);
    for(auto &a:p){long double norm=0;for(auto &x:a){x=out.real();require(fabsl(x)<=2);norm+=x*x;}require(norm<=1+1e-9L*max(1.0L,norm));}
    out.end();long double actual=10;
    for(int i=0;i<n;++i)for(int j=0;j<i;++j){long double d=0;for(int h=0;h<3;++h){long double t=p[i][h]-p[j][h];d+=t*t;}actual=min(actual,d);}
    actual=sqrtl(actual);require(fabsl(actual-claimed)<=1e-6L*max({1.0L,fabsl(actual),fabsl(claimed)}));
    long double low=60*claimed/ref;
    if(low<=60)return double(max(0.0L,low));
    return double(min(100.0L,60+logl(claimed/ref)));
}
