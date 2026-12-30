#include "../common.hpp"
struct C { double x,y,z; };
double check(int argc,char**argv) {
    if (argc!=4) throw Bad{};
    int n=input_int(argv[1]);
    Tokens out(argv[2]);
    vector<C> cs;
    cs.reserve(n);
    double rho=1;
    for (int i=0;i<n;i++) {
        double x=out.real(),y=out.real(),z=out.real();
        if (x < -1e-12 || y < -1e-12 || z < -1e-12 ||
            x > 1+1e-12 || y > 1+1e-12 || z > 1+1e-12) throw Bad{};
        rho=min({rho,x,y,z,1-x,1-y,1-z});
        cs.push_back({x,y,z});
    }
    out.end();
    double d2=4*rho*rho;
    for (int i=0;i<n;i++) for (int j=0;j<i;j++) {
        double dx=cs[i].x-cs[j].x,dy=cs[i].y-cs[j].y,dz=cs[i].z-cs[j].z;
        d2=min(d2,dx*dx+dy*dy+dz*dz);
    }
    rho=min(rho,.5*sqrt(max(0.0,d2)));
    int k=1;
    while (1LL*k*k*k<n) k++;
    double B=round((.5/k)*1e12)/1e12;
    double R=round(pow(4*sqrt(2.0)*n,-1.0/3)*1e12)/1e12;
    if (R<=B+1e-15) return rho+1e-18>=R?60:0;
    double low=60*max(0.0,(rho-B)/(R-B));
    if (low<=60) return low;
    return min(100.0,60+log(rho/R));
}
int main(int argc,char**argv) {
    try { points(check(argc,argv)); }
    catch (...) { points(0); }
}
