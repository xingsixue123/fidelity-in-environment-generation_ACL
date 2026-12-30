#include "common.hpp"
int main(int argc,char**argv){return checkedMain(argc,argv,[](Reader&in,Reader&out,const char*refpath){
    long double R;
    try{Reader ref(refpath);R=ref.real();if(!(R>0))throw Invalid{};}
    catch(...){throw GraderError{"Problem 112 requires the exact positive stored reference distance as the first value of the reference file"};}
    int n=in.integer(2,1000);long double claim=out.real();need(claim>=0);
    vector<array<long double,3>>p(n);
    for(auto&a:p){for(auto&v:a)v=out.real();long double sq=0;for(auto v:a)sq+=v*v;need(isfinite(sq)&&sq<=1+1e-9L);}
    need(out.end());long double actual=10;
    for(int i=0;i<n;++i)for(int j=0;j<i;++j){long double sq=0;for(int k=0;k<3;++k){auto d=p[i][k]-p[j][k];sq+=d*d;}actual=min(actual,sqrtl(sq));}
    need(fabsl(claim-actual)<=1e-6L*max({1.0L,fabsl(claim),fabsl(actual)}));
    long double ratio=claim/R;
    if(ratio<=1)return double(60*ratio);
    return double(min(100.0L,60+logl(ratio)));
});}
