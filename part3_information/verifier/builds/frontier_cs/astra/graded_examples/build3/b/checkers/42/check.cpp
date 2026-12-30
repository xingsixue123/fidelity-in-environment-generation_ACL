#include "common.hpp"

struct Square { double x,y,c,s; };
struct Key { double x,y; bool operator==(const Key& b)const{return x==b.x&&y==b.y;} };
struct Hash { size_t operator()(const Key& k)const { size_t h=hash<double>{}(k.x);return h^(hash<double>{}(k.y)+0x9e3779b97f4a7c15ull+(h<<6)+(h>>2)); } };
bool separated(const Square&a,const Square&b) {
    double dx=b.x-a.x,dy=b.y-a.y;
    for(auto axis:array<pair<double,double>,4>{{{a.c,a.s},{-a.s,a.c},{b.c,b.s},{-b.s,b.c}}}) {
        double u=axis.first,v=axis.second;
        double ra=.5*(abs(a.c*u+a.s*v)+abs(-a.s*u+a.c*v));
        double rb=.5*(abs(b.c*u+b.s*v)+abs(-b.s*u+b.c*v));
        if(abs(dx*u+dy*v)>=ra+rb-1e-7) return true;
    }
    return false;
}
double check(Reader& in,Reader& out,Reader& ref) {
    int n=in.bounded(1,100000); double L=out.real(); require(L>0);
    vector<Square> a; a.reserve(n); unordered_map<Key,vector<int>,Hash> grid; grid.reserve(n*2);
    const double pi=acos(-1.0);
    for(int i=0;i<n;i++) {
        double x=out.real(),y=out.real(),angle=out.real(); require(angle>=0 && angle<180);
        Square s{x,y,cos(angle*pi/180),sin(angle*pi/180)}; double e=.5*(abs(s.c)+abs(s.s));
        require(x-e>=-1e-7 && y-e>=-1e-7 && x+e<=L+1e-7 && y+e<=L+1e-7);
        Key key{floor(x/2),floor(y/2)};
        for(int dx=-1;dx<=1;dx++) for(int dy=-1;dy<=1;dy++) {
            auto it=grid.find({key.x+dx,key.y+dy});
            if(it!=grid.end()) for(int j:it->second) require(separated(s,a[j]));
        }
        grid[key].push_back(i);a.push_back(s);
    }
    out.eof(); int root=(int)sqrt(n); if(root*root==n) return L<=root+1e-12?100:0;
    double s=ref.real(); return minimize(L,s);
}
