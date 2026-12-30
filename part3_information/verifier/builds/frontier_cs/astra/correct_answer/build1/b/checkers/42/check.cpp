#include "common.hpp"
struct Square { double x,y,c,s,h; };
static bool disjoint(const Square& a,const Square& b) {
    constexpr double eps=1e-7;
    double dx=b.x-a.x,dy=b.y-a.y;
    auto separated=[&](double ux,double uy) {
        double ra=.5*(abs(a.c*ux+a.s*uy)+abs(-a.s*ux+a.c*uy));
        double rb=.5*(abs(b.c*ux+b.s*uy)+abs(-b.s*ux+b.c*uy));
        return ra+rb-abs(dx*ux+dy*uy)<=eps;
    };
    return separated(a.c,a.s) || separated(-a.s,a.c) ||
           separated(b.c,b.s) || separated(-b.s,b.c);
}
int main(int argc,char** argv) {
    return checked_main(argc,argv,[](Reader& in,Reader& out,const char* ref)->long double {
        int n=in.integer(1,100000);
        double L=out.real(); require(L>0);
        vector<Square> a(n);
        constexpr double eps=1e-7, reach=1.414213562373096;
        for (auto& p:a) {
            p.x=out.real(); p.y=out.real(); double angle=out.real();
            require(angle>=0 && angle<180);
            double rad=angle*(acos(-1.0)/180);
            p.c=cos(rad); p.s=sin(rad); p.h=.5*(abs(p.c)+abs(p.s));
            // Difference form also works for very large finite coordinates.
            require(p.x>=p.h-eps && p.y>=p.h-eps &&
                    L-p.x>=p.h-eps && L-p.y>=p.h-eps);
        }
        out.end();
        sort(a.begin(),a.end(),[](const Square& x,const Square& y){return x.x<y.x;});
        set<pair<double,int>> active;
        int first=0;
        for (int i=0;i<n;++i) {
            while (first<i && a[i].x-a[first].x>reach) {
                active.erase({a[first].y,first}); ++first;
            }
            auto it=active.lower_bound({a[i].y-reach,INT_MIN});
            for (;it!=active.end() && it->first<=a[i].y+reach;++it)
                require(disjoint(a[i],a[it->second]));
            active.insert({a[i].y,i});
        }
        int root=sqrt(n);
        if (root*root==n) return L<=root+1e-12 ? 100 : 0;
        Reader r(ref); double s=r.real(); r.end(); require(s>0);
        return min_score(L,s);
    });
}
