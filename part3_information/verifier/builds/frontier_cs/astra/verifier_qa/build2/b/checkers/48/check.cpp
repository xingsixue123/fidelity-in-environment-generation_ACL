#include "common.hpp"
using namespace checker;
int main(int argc, char** argv) {
    return run(argc, argv, [](ifstream& in, Output& out, ifstream& ref) -> long double {
        int n;
        require(bool(in >> n) && n >= 2 && n <= 4096);
        double baseline=(double)reference(ref), target=(double)reference(ref);
        require(baseline > 0 && target > 0);
        vector<array<double,3>> centers(n);
        double radius=0.5;
        for (auto& c : centers) for (double& x : c) {
            x=out.real();
            require(x >= -1e-12 && x <= 1+1e-12);
            radius=min(radius,min(x,1-x));
        }
        out.finish();
        // A tolerated outward coordinate or coincident centers implies zero radius.
        if (radius <= 0) return 0;
        double closest2=numeric_limits<double>::infinity();
        for (int i=0; i<n; ++i) for (int j=0; j<i; ++j) {
            double dx=centers[i][0]-centers[j][0];
            double dy=centers[i][1]-centers[j][1];
            double dz=centers[i][2]-centers[j][2];
            closest2=min(closest2,dx*dx+dy*dy+dz*dz);
        }
        radius=min(radius,0.5*sqrt(closest2));
        if (target <= baseline+1e-15) return radius+1e-18 >= target ? 60 : 0;
        double low=60*max(0.0,(radius-baseline)/(target-baseline));
        return low <= 60 ? low : min(100.0,60+log(radius/target));
    });
}
