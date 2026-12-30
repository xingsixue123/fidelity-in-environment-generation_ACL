#include "common.hpp"
struct Point { double x,y,z; };
int main(int argc,char** argv) {
    return checked_main(argc,argv,[](Reader& in,Reader& out,const char* ref)->long double {
        int n=in.integer(2,4096);
        vector<Point> a(n);
        double rho=.5;
        for (auto& p:a) {
            p.x=out.real(); p.y=out.real(); p.z=out.real();
            for (double v:{p.x,p.y,p.z}) {
                require(v>=-1e-12 && v<=1+1e-12);
                rho=min(rho,min(v,1-v));
            }
        }
        out.end();
        double minD2=4;
        for (int i=0;i<n;++i) for (int j=0;j<i;++j) {
            double dx=a[i].x-a[j].x,dy=a[i].y-a[j].y,dz=a[i].z-a[j].z;
            minD2=min(minD2,dx*dx+dy*dy+dz*dz);
        }
        rho=max(0.,min(rho,.5*sqrt(minD2)));
        Reader r(ref); double B=r.real(),R=r.real(); r.end(); require(B>=0 && R>=B);
        if (R<=B+1e-15) return rho+1e-18>=R ? 60 : 0;
        if (rho<=R) return 60.L*max(0.,(rho-B)/(R-B));
        return min(100.L,60+logl((long double)rho/R));
    });
}
