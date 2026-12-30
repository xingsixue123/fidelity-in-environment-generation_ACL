#include "common.hpp"
struct Square { ld x,y,c,s; };
static bool disjoint(const Square& a,const Square& b) {
    ld dx=b.x-a.x,dy=b.y-a.y;
    for(auto [ux,uy]:array<pair<ld,ld>,4>{{{a.c,a.s},{-a.s,a.c},{b.c,b.s},{-b.s,b.c}}}) {
        ld ra=.5L*(fabsl(a.c*ux+a.s*uy)+fabsl(-a.s*ux+a.c*uy));
        ld rb=.5L*(fabsl(b.c*ux+b.s*uy)+fabsl(-b.s*ux+b.c*uy));
        if(ra+rb-fabsl(dx*ux+dy*uy)<=1e-7L) return true;
    }
    return false;
}
ld check(Reader& in,Reader& out,const char* ref) {
    int n=in.integer(1,100000); ld L=out.real(); need(L>0);
    vector<Square> a(n);
    for(auto& p:a) {
        p.x=out.real(); p.y=out.real(); double angle=out.real(); need(angle>=0 && angle<180);
        ld rad=ld(angle)*acosl(-1.L)/180; p.c=cosl(rad); p.s=sinl(rad);
        ld h=.5L*(fabsl(p.c)+fabsl(p.s));
        need(p.x>=h-1e-7L && p.y>=h-1e-7L && L-p.x>=h-1e-7L && L-p.y>=h-1e-7L);
    }
    out.end();
    sort(a.begin(),a.end(),[](const Square& p,const Square& q){return p.x<q.x;});
    multimap<ld,int> active; vector<multimap<ld,int>::iterator> handles(n); int left=0;
    for(int i=0;i<n;++i) {
        while(left<i && a[i].x-a[left].x>1.5L) { active.erase(handles[left]); ++left; }
        auto end=active.upper_bound(a[i].y+1.5L);
        for(auto it=active.lower_bound(a[i].y-1.5L);it!=end;++it) need(disjoint(a[i],a[it->second]));
        handles[i]=active.emplace(a[i].y,i);
    }
    int root=sqrt(n);
    if(root*root==n) return L<=ld(double(root)+1e-12)?100:0;
    Reader r(ref); ld s=r.real(); r.end(); need(s>0); return minimize(L,s);
}
