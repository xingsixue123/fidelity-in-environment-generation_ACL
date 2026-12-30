#include "common.hpp"
long double solve(char** av) {
    Tokens in(av[1],1024),out(av[2],2<<20),ref(av[3],2<<20);
    int n=in.integer(2,1000); long double claimed=out.real(); need(claimed>=0 && claimed<=2.00001L);
    vector<array<long double,3>> p(n);
    for(auto& a:p) {long double r2=0; for(auto& v:a){v=out.real(); need(fabsl(v)<=1.000000001L); r2+=v*v;} need(r2<=1+1e-9L);}
    long double d2=10;
    for(int i=0;i<n;++i)for(int j=0;j<i;++j) {long double v=0; for(int k=0;k<3;++k)v+=(p[i][k]-p[j][k])*(p[i][k]-p[j][k]); d2=min(d2,v);}
    long double actual=sqrtl(d2);
    need(fabsl(claimed-actual)<=1e-6L*max({1.L,fabsl(claimed),actual}));
    long double r=ref.real(); need(r>0 && r<=2.000000001L);
    in.finish(); out.finish(); return maximize_score(claimed,r,60*claimed/r);
}
int main(int c,char** v){return run_checker(c,v,solve);}
