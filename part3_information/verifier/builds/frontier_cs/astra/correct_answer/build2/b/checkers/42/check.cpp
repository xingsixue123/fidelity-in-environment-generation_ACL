#include "common.hpp"
struct Square { double x,y; ld c,s,h; };
static bool disjoint(const Square &a, const Square &b) {
    ld dx=(ld)b.x-a.x, dy=(ld)b.y-a.y;
    const ld eps=1e-7L;
    for (auto [ux,uy]:array<pair<ld,ld>,4>{{{a.c,a.s},{-a.s,a.c},{b.c,b.s},{-b.s,b.c}}}) {
        ld ra=(fabsl(a.c*ux+a.s*uy)+fabsl(-a.s*ux+a.c*uy))/2;
        ld rb=(fabsl(b.c*ux+b.s*uy)+fabsl(-b.s*ux+b.c*uy))/2;
        if (ra+rb-fabsl(dx*ux+dy*uy)<=eps) return true;
    }
    return false;
}
int main(int argc, char **argv) {
    return checker(argc,argv,[](Reader& in,Reader& out,const char* ref)->ld {
        int n=in.integer(1,100000); in.finish();
        double L=out.real(); need(L>0);
        vector<Square> p(n);
        for (auto &a:p) {
            a.x=out.real(); a.y=out.real(); double angle=out.real();
            need(angle>=0 && angle<180);
            ld t=(ld)angle*acosl(-1.L)/180;
            a.c=cosl(t); a.s=sinl(t); a.h=(fabsl(a.c)+fabsl(a.s))/2;
            // Subtract coordinates first, avoiding cancellation of the half-width
            // when the container is very large.
            need((ld)a.x>=a.h-1e-7L && (ld)a.y>=a.h-1e-7L);
            need((ld)L-a.x>=a.h-1e-7L && (ld)L-a.y>=a.h-1e-7L);
        }
        out.finish();
        sort(p.begin(),p.end(),[](const Square&a,const Square&b){return a.x<b.x;});
        set<pair<double,int>> active;
        int first=0;
        for (int i=0;i<n;++i) {
            while (first<i && (ld)p[i].x-p[first].x>2) {
                active.erase({p[first].y,first}); ++first;
            }
            auto it=active.lower_bound({p[i].y-2,-1});
            for (;it!=active.end() && (ld)it->first-p[i].y<=2;++it)
                need(disjoint(p[it->second],p[i]));
            active.insert({p[i].y,i});
        }
        int root=sqrt(n);
        if (root*root==n) return (ld)L<=root+1e-12L ? 100 : 0;
        Reader r(ref); need(r.integer()==n); ld s=r.real(); r.finish(); need(s>0);
        return logarithmic(60*s/L,s/L);
    });
}
