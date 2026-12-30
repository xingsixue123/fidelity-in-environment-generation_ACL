#include "../common.hpp"
int main(int argc,char**argv){return run_checker(argc,argv,[](char**a){
    Reader in(a[1]),out(a[2],1024*1024),ref(a[3]);int n=in.integer(2,1000);long double R=ref.real();require(R>0&&R<=2.00000001L);
    long double X=out.real();require(X>=0&&X<=2.00001L);vector<array<long double,3>>p(n);
    for(auto&v:p){long double norm=0;for(auto&x:v){x=out.real();require(fabsl(x)<=1.00000001L);norm+=x*x;}require(norm<=1+1e-9L*max(1.0L,norm));}
    out.end();long double best=4.1L;
    for(int i=0;i<n;++i)for(int j=0;j<i;++j){long double dd=0;for(int z=0;z<3;++z){auto d=p[i][z]-p[j][z];dd+=d*d;}best=min(best,dd);}
    best=sqrtl(best);require(fabsl(X-best)<=1e-6L*max({1.0L,fabsl(X),fabsl(best)}));
    double r=X/R;return r<=1?60*r:min(100.0,60+log(r));
});}
