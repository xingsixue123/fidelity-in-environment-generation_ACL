#include "common.hpp"
int main(int argc,char**argv){return checked(argc,[&](){
    ifstream in(argv[1]); int n; need(bool(in>>n));
    Reader out(argv[2]); vector<array<double,3>> p(n); double rho=0.5;
    for(auto &a:p) for(double &v:a) {
        v=out.real(); need(v>=-1e-12&&v<=1+1e-12);
        rho=min({rho,v,1-v});
    }
    out.finish(); double d2=4*rho*rho;
    for(int i=0;i<n;i++) for(int j=0;j<i;j++) {
        double x=p[i][0]-p[j][0],y=p[i][1]-p[j][1],z=p[i][2]-p[j][2];
        d2=min(d2,x*x+y*y+z*z);
    }
    rho=max(0.0,min(rho,0.5*sqrt(d2)));
    Reader ref(argv[3]); double B=ref.real(),R=ref.real(); need(B>=0&&R>0);
    if(R<=B+1e-15) return rho+1e-18>=R?60.0:0.0;
    double low=60*max(0.0,(rho-B)/(R-B));
    return low<=60?low:min(100.0,60+log(rho/R));
});}
