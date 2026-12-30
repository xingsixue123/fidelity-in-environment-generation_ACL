#include "common.hpp"
double solve(Reader& in,Reader& out,Reader& ref) {
    int n=in.integer(2,1000000);
    vector<array<double,3>> a(n); double radius=0.5;
    for(auto& p:a) for(auto& x:p) {
        x=out.real();require(x>=-1e-12 && x<=1+1e-12);
        radius=min({radius,x,1-x});
    }
    out.end(); double B=ref.real(),R=ref.real();require(B>=0 && R>0);
    // At or below B all ordinary-branch scores are zero, so this is also
    // an exact early-out for degenerate and very crowded outputs.
    if(R>B+1e-15 && radius<=B) return 0;
    double d2=4*radius*radius;
    for(int i=0;i<n;i++) for(int j=0;j<i;j++) {
        double dx=a[i][0]-a[j][0],dy=a[i][1]-a[j][1],dz=a[i][2]-a[j][2];
        d2=min(d2,dx*dx+dy*dy+dz*dz);
        if(R>B+1e-15 && d2<=4*B*B) return 0;
    }
    radius=min(radius,0.5*sqrt(d2));
    if(R<=B+1e-15) return radius+1e-18>=R ? 60 : 0;
    double low=60*max(0.0,(radius-B)/(R-B));
    return low<=60 ? low : min(100.0,60+log(radius/R));
}
