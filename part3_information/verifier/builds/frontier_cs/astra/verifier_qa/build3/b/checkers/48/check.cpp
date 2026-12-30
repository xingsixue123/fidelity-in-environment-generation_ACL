#include "common.hpp"
using namespace grading;
int main(int argc, char** argv) { return run(argc, argv, [](istream& in, Output& out, const char* ref) -> long double {
    int n; require(bool(in >> n) && n>=2 && n<=4096);
    ifstream ans(ref); double b,r;
    require(bool(ans>>b>>r) && isfinite(b) && isfinite(r) && b>0 && r>0);
    vector<array<double,3>> p(n);
    double rho = 0.5;
    for (auto& v : p) for (double& x : v) {
        x = out.real();
        require(x>=-1e-12 && x<=1+1e-12);
        rho = min(rho, min(x,1-x));
    }
    out.finish();
    double dist2 = 4;
    for (int i=0;i<n;++i) for (int j=0;j<i;++j) {
        double dx=p[i][0]-p[j][0],dy=p[i][1]-p[j][1],dz=p[i][2]-p[j][2];
        dist2 = min(dist2, dx*dx+dy*dy+dz*dz);
    }
    rho = min(rho, 0.5*sqrt(dist2));
    if (r<=b+1e-15) return rho+1e-18>=r ? 60 : 0;
    double low = 60*max(0.0,(rho-b)/(r-b));
    return low<=60 ? low : min(100.0,60+log(rho/r));
}); }
