#include "common.hpp"
struct Square { double x,y,c,s; };
static bool disjoint(const Square& a,const Square& b) {
    constexpr double eps=1e-7;
    double dx=a.x-b.x,dy=a.y-b.y;
    if(abs(dx)>1.414213562373096 || abs(dy)>1.414213562373096) return true;
    double c=a.c*b.c+a.s*b.s, s=a.c*b.s-a.s*b.c;
    double reach=0.5*(1+abs(c)+abs(s));
    return abs(dx*a.c+dy*a.s)>=reach-eps ||
           abs(-dx*a.s+dy*a.c)>=reach-eps ||
           abs(dx*b.c+dy*b.s)>=reach-eps ||
           abs(-dx*b.s+dy*b.c)>=reach-eps;
}
double solve(Reader& in,Reader& out,Reader& ref) {
    int n=in.integer(1,100000); double L=out.real(); require(L>0);
    vector<Square> a; a.reserve(n);
    // A width-two bucket has only constantly many non-overlapping unit
    // squares. Ordered keys also work for very large finite coordinates.
    map<pair<double,double>,vector<int>> buckets;
    for(int i=0;i<n;i++) {
        Square q; q.x=out.real();q.y=out.real(); double angle=out.real();
        require(angle>=0 && angle<180);
        double t=angle*(acos(-1.0)/180);q.c=cos(t);q.s=sin(t);
        double extent=0.5*(abs(q.c)+abs(q.s));
        require(q.x>=extent-1e-7 && q.y>=extent-1e-7 &&
                L-q.x>=extent-1e-7 && L-q.y>=extent-1e-7);
        double bx=floor(q.x/2),by=floor(q.y/2);
        for(int dx=-1;dx<=1;dx++) for(int dy=-1;dy<=1;dy++) {
            auto it=buckets.find({bx+dx,by+dy});
            if(it!=buckets.end()) for(int j:it->second) require(disjoint(q,a[j]));
        }
        buckets[{bx,by}].push_back(i); a.push_back(q);
    }
    out.end(); int root=sqrt(n);
    if(root*root==n) return L<=root+1e-12 ? 100 : 0;
    double s=ref.real(); return minimize(L,s);
}
