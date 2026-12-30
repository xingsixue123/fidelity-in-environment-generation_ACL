#include "common.h"
struct Square { long double x,y,ux,uy; int id; };
int main(int argc, char **argv) {
    return run_checker(argc, argv, [](char **a) -> long double {
        Reader in(a[1]), out(a[2]);
        int n=in.integer(1,100000);
        long double L=out.real(); require(L>0);
        constexpr long double eps=1e-7L;
        vector<Square> s(n);
        for (int i=0;i<n;++i) {
            long double x=out.real(),y=out.real(),angle=out.real();
            require(angle>=0 && angle<180);
            long double t=angle*acosl(-1.L)/180, u=cosl(t),v=sinl(t);
            long double h=(fabsl(u)+fabsl(v))/2;
            // Subtract centers first: adding h to a huge coordinate loses h.
            require(x>=h-eps && y>=h-eps && L-x>=h-eps && L-y>=h-eps);
            s[i]={x,y,u,v,i};
        }
        out.end();
        sort(s.begin(),s.end(),[](const Square &p,const Square &q){return p.x<q.x;});
        const long double reach=sqrtl(2.L)+eps;
        set<pair<long double,int>> active;
        int left=0;
        for (int i=0;i<n;++i) {
            while(left<i && s[i].x-s[left].x>reach) {
                active.erase({s[left].y,left}); ++left;
            }
            auto it=active.lower_bound({s[i].y-reach,-1});
            for (;it!=active.end() && it->first<=s[i].y+reach;++it) {
                const auto &p=s[i]; const auto &q=s[it->second];
                long double dx=p.x-q.x,dy=p.y-q.y;
                long double c=fabsl(p.ux*q.ux+p.uy*q.uy);
                long double d=fabsl(p.ux*q.uy-p.uy*q.ux);
                long double radius=(1+c+d)/2;
                long double gap=max({fabsl(dx*p.ux+dy*p.uy),fabsl(-dx*p.uy+dy*p.ux),
                                     fabsl(dx*q.ux+dy*q.uy),fabsl(-dx*q.uy+dy*q.ux)})-radius;
                require(gap>=-eps);
            }
            active.insert({s[i].y,i});
        }
        long long root=llround(sqrtl(n));
        if(root*root==n) return L<=root+1e-12L ? 100 : 0;
        Reader ref(a[3]); long double comparison=ref.real(); require(comparison>0);
        return min_score(L,comparison);
    });
}
