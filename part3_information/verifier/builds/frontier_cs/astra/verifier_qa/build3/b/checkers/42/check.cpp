#include "common.hpp"
using namespace grading;
struct Square { long double x,y,c,s; };
static bool disjoint(const Square& a, const Square& b) {
    constexpr long double eps=1e-7L;
    long double dx=b.x-a.x,dy=b.y-a.y;
    // Each square contributes its two unit edge normals.
    for (auto v : {pair<long double,long double>{a.c,a.s}, {-a.s,a.c},
                   {b.c,b.s}, {-b.s,b.c}}) {
        auto radius = [&](const Square& q) {
            return 0.5L*(fabsl(v.first*q.c+v.second*q.s)
                        +fabsl(-v.first*q.s+v.second*q.c));
        };
        long double overlap=radius(a)+radius(b)-fabsl(dx*v.first+dy*v.second);
        if (overlap<=eps) return true;
    }
    return false;
}
int main(int argc, char** argv) { return run(argc, argv, [](istream& in, Output& out, const char* ref) -> long double {
    int n; require(bool(in>>n) && n>=1 && n<=100000);
    long double side=out.real(); require(side>0);
    vector<Square> p(n);
    const long double pi=acosl(-1.L),eps=1e-7L;
    for (auto& q:p) {
        q.x=out.real(); q.y=out.real();
        double angle=out.real(); require(angle>=0 && angle<180);
        q.c=cosl(angle*pi/180); q.s=sinl(angle*pi/180);
        long double h=0.5L*(fabsl(q.c)+fabsl(q.s));
        require(q.x>=h-eps && q.y>=h-eps && side-q.x>=h-eps && side-q.y>=h-eps);
    }
    out.finish();
    sort(p.begin(),p.end(),[](const Square& a,const Square& b) {
        return a.x<b.x || (a.x==b.x && a.y<b.y);
    });
    // Overlapping unit squares have |dx|,|dy|<=sqrt(2). A feasible
    // prefix has bounded density, so the range queries examine O(n) pairs.
    const long double reach=sqrtl(2.L)+1e-12L;
    set<pair<long double,int>> active;
    int left=0;
    for (int i=0;i<n;++i) {
        while (left<i && p[i].x-p[left].x>reach) {
            active.erase({p[left].y,left}); ++left;
        }
        auto it=active.lower_bound({p[i].y-reach,-1});
        while (it!=active.end() && it->first<=p[i].y+reach) {
            require(disjoint(p[i],p[it->second])); ++it;
        }
        active.insert({p[i].y,i});
    }
    int k=sqrt(n);
    if (k*k==n) return side<=k+1e-12L ? 100 : 0;
    long double r=reference(ref); require(r>0);
    return side>=r ? 60*r/side : min(100.L,60+logl(r/side));
}); }
