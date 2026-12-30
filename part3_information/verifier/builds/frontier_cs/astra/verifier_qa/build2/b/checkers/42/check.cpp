#include "common.hpp"
using namespace checker;
struct Square {
    double x, y;
    long double c, s, extent;
};
static bool disjoint(const Square& a, const Square& b) {
    constexpr long double eps = 1e-7L;
    long double dx = (long double)b.x-a.x, dy = (long double)b.y-a.y;
    if (fabsl(dx) >= a.extent+b.extent || fabsl(dy) >= a.extent+b.extent) return true;
    long double projection = 0.5L * (fabsl(a.c*b.c+a.s*b.s) + fabsl(a.c*b.s-a.s*b.c));
    // Each square contributes half a unit on its own edge normals; the other
    // square's projected half-width is the same on all four tested axes.
    long double reach = 0.5L + projection;
    return reach-fabsl(dx*a.c+dy*a.s) <= eps ||
           reach-fabsl(-dx*a.s+dy*a.c) <= eps ||
           reach-fabsl(dx*b.c+dy*b.s) <= eps ||
           reach-fabsl(-dx*b.s+dy*b.c) <= eps;
}
int main(int argc, char** argv) {
    return run(argc, argv, [](ifstream& in, Output& out, ifstream& ref) -> long double {
        int n;
        require(bool(in >> n) && n >= 1 && n <= 100000);
        double length = out.real();
        require(length > 0);
        vector<Square> squares;
        squares.reserve(n);
        // Two-unit cells; ordered keys avoid hash-collision attacks. Double cell
        // coordinates also support arbitrarily large finite submitted coordinates.
        map<pair<double,double>, vector<int>> grid;
        const long double pi = acosl(-1.0L), eps = 1e-7L;
        for (int i=0; i<n; ++i) {
            double x=out.real(), y=out.real(), angle=out.real();
            require(angle >= 0 && angle < 180);
            Square q{x,y,cosl(angle*pi/180),sinl(angle*pi/180),0};
            q.extent = (fabsl(q.c)+fabsl(q.s))/2;
            require((long double)x >= q.extent-eps && (long double)y >= q.extent-eps &&
                    (long double)length-x >= q.extent-eps && (long double)length-y >= q.extent-eps);
            double gx=floor(x/2), gy=floor(y/2);
            for (int a=-1; a<=1; ++a) for (int b=-1; b<=1; ++b) {
                auto it=grid.find({gx+a,gy+b});
                if (it != grid.end()) for (int j : it->second) require(disjoint(q,squares[j]));
            }
            grid[{gx,gy}].push_back(i);
            squares.push_back(q);
        }
        out.finish();
        int side = sqrt(n);
        if (side*side == n) return (long double)length <= side+1e-12L ? 100 : 0;
        long double comparison=reference(ref);
        return minimize(length, comparison);
    });
}
