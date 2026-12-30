#include "common.hpp"
ld check(Reader& in,Reader& out,const char* ref) {
    int n=in.integer(2,1000000);
    struct Point { double x,y,z; }; vector<Point> a(n); double radius=.5;
    for(auto& p:a) {
        p={out.real(),out.real(),out.real()};
        for(double x:{p.x,p.y,p.z}) {
            need(x>=-1e-12 && x<=1+1e-12); radius=min(radius,min(x,1-x));
        }
    }
    out.end();
    // Official n<=4096. A sorted sweep also avoids quadratic work on larger n
    // when the already known face-distance bound is small.
    sort(a.begin(),a.end(),[](const Point& p,const Point& q){return p.x<q.x;});
    if(radius>0) for(int i=0;i<n;++i) for(int j=i-1;j>=0;--j) {
        double dx=a[i].x-a[j].x; if(dx>2*radius) break;
        double dy=a[i].y-a[j].y,dz=a[i].z-a[j].z;
        radius=min(radius,.5*sqrt(dx*dx+dy*dy+dz*dz));
        if(radius==0) break;
    }
    radius=max(0.,radius);
    Reader r(ref); double B=r.real(),R=r.real(); r.end(); need(B>=0 && R>0);
    if(R<=B+1e-15) return radius+1e-18>=R?60:0;
    if(radius<=R) return 60*max(0.,(radius-B)/(R-B));
    return upper(ld(radius)/R);
}
