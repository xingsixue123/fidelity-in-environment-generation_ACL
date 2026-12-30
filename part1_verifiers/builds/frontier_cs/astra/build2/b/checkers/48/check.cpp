#include "common.h"
int main(int argc, char **argv) {
    return run_checker(argc, argv, [](char **a) -> long double {
        Reader in(a[1]),out(a[2]);
        int n=in.integer(2,1000000);
        // Official inputs have n<=4096, for which the specified all-pairs method is used.
        require(n<=4096);
        vector<array<double,3>> p(n);
        double rho=0.5;
        for(auto &v:p) for(double &x:v) {
            x=out.real(); require(x>=-1e-12 && x<=1+1e-12);
            rho=min(rho,min(x,1-x));
        }
        out.end();
        double d2=4*rho*rho;
        for(int i=0;i<n;++i) for(int j=0;j<i;++j) {
            double x=p[i][0]-p[j][0],y=p[i][1]-p[j][1],z=p[i][2]-p[j][2];
            d2=min(d2,x*x+y*y+z*z);
        }
        rho=max(0.,min(rho,0.5*sqrt(d2)));
        Reader ref(a[3]); double B=ref.real(),R=ref.real();
        require(B>=0 && R>0 && R>=B);
        if(R<=B+1e-15) return rho+1e-18>=R ? 60 : 0;
        double low=60*max(0.,(rho-B)/(R-B));
        return low<=60 ? low : min(100.,60+log(rho/R));
    });
}
