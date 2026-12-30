#include "../common.hpp"

struct Sq { double x,y,c,s,extent; };
struct Key {
    double x,y;
    bool operator==(const Key& o) const { return x==o.x && y==o.y; }
};
struct Hash {
    size_t operator()(const Key& k) const {
        auto h=[](double x) { if (x==0) x=0; return hash<double>{}(x); };
        size_t a=h(k.x), b=h(k.y);
        return a^(b+0x9e3779b97f4a7c15ULL+(a<<6)+(a>>2));
    }
};
bool disjoint(const Sq& a,const Sq& b) {
    double dx=b.x-a.x,dy=b.y-a.y;
    if (abs(dx)>1.4142135623730952+1e-7 || abs(dy)>1.4142135623730952+1e-7) return true;
    double axes[4][2]={{a.c,a.s},{-a.s,a.c},{b.c,b.s},{-b.s,b.c}};
    for (auto &axis:axes) {
        double ux=axis[0],uy=axis[1];
        double d=abs(dx*ux+dy*uy);
        double ha=.5*(abs(a.c*ux+a.s*uy)+abs(-a.s*ux+a.c*uy));
        double hb=.5*(abs(b.c*ux+b.s*uy)+abs(-b.s*ux+b.c*uy));
        if (ha+hb-d<=1e-7) return true;
    }
    return false;
}
double reference(int n) {
    static const map<int,double> s={{5,2.7072},{10,3.7071067811865475},{17,4.6756},
      {19,4.885618083164127},{26,5.621320343559643},{28,5.82842712474619},
      {29,5.9344},{44,7},{55,7.9871},{66,8.65685424949238},
      {67,8.707106781186548},{68,8.822875655532295},{74,9},
      {85,9.742640687119286},{89,9.949747468305834}};
    double factor=1;
    while (n>100) { n=(n+3)/4; factor*=2; }
    auto it=s.find(n);
    if (it==s.end()) throw Bad{};
    return factor*it->second;
}
double check(int argc,char**argv) {
    if (argc!=4) throw Bad{};
    int n=input_int(argv[1]);
    Tokens out(argv[2]);
    double L=out.real();
    vector<Sq> squares;
    squares.reserve(n);
    unordered_map<Key,vector<int>,Hash> buckets;
    buckets.reserve(n*2);
    const double pi=acos(-1.0);
    for (int i=0;i<n;i++) {
        double x=out.real(),y=out.real(),angle=out.real();
        if (!(angle>=0 && angle<180)) throw Bad{};
        double rad=angle*pi/180,c=cos(rad),s=sin(rad);
        double e=.5*(abs(c)+abs(s));
        if (x-e < -1e-7 || y-e < -1e-7 || x+e > L+1e-7 || y+e > L+1e-7) throw Bad{};
        Sq cur{x,y,c,s,e};
        double bx=floor(x/1.5),by=floor(y/1.5);
        for (int dx=-1;dx<=1;dx++) for (int dy=-1;dy<=1;dy++) {
            Key key{bx+dx,by+dy};
            auto it=buckets.find(key);
            if (it!=buckets.end()) for (int j:it->second)
                if (!disjoint(cur,squares[j])) throw Bad{};
        }
        buckets[{bx,by}].push_back(i);
        squares.push_back(cur);
    }
    out.end();
    int root=(int)llround(sqrt((double)n));
    if (root*root==n) return L<=root+1e-12?100:0;
    double ref=reference(n),low=60*ref/L;
    if (low<=60) return max(0.0,low);
    return min(100.0,60+log(ref/L));
}
int main(int argc,char**argv) {
    try { points(check(argc,argv)); }
    catch (...) { points(0); }
}
