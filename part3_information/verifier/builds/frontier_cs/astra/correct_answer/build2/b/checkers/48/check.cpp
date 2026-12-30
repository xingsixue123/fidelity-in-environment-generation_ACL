#include "common.hpp"
int main(int argc,char **argv) {
    return checker(argc,argv,[](Reader& in,Reader& out,const char* ref)->ld {
        int n=in.integer(2,4096); in.finish();
        vector<array<double,3>> p(n); double face=1;
        for (auto &v:p) for (double &x:v) {
            x=out.real(); need(x>=-1e-12 && x<=1+1e-12);
            face=min(face,min(x,1-x));
        }
        out.finish();
        double d2=3;
        for(int i=0;i<n;++i) for(int j=0;j<i;++j) {
            double dx=p[i][0]-p[j][0],dy=p[i][1]-p[j][1],dz=p[i][2]-p[j][2];
            d2=min(d2,dx*dx+dy*dy+dz*dz);
        }
        double rho=max(0.0,min(face,0.5*sqrt(d2)));
        Reader r(ref); need(r.integer()==n); double B=r.real(),R=r.real(); r.finish();
        need(B>=0 && R>0);
        if(R<=B+1e-15) return rho+1e-18>=R ? 60 : 0;
        double low=60*max(0.0,(rho-B)/(R-B));
        return logarithmic(low,(ld)rho/R);
    });
}
