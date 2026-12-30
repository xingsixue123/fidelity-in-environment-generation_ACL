#include <bits/stdc++.h>
using namespace std;
struct S {double x,y,c,s;};
struct H {size_t operator()(const pair<double,double>&p)const noexcept {
    size_t x=hash<double>{}(p.first),y=hash<double>{}(p.second);
    return x^(y+0x9e3779b97f4a7c15ULL+(x<<6)+(x>>2));
}};
bool separated(const S&a,const S&b,double ux,double uy){
    double ar=.5*(abs(ux*a.c+uy*a.s)+abs(-ux*a.s+uy*a.c));
    double br=.5*(abs(ux*b.c+uy*b.s)+abs(-ux*b.s+uy*b.c));
    return abs(ux*(a.x-b.x)+uy*(a.y-b.y))>=ar+br-1e-7;
}
bool okay(const S&a,const S&b){
    if(abs(a.x-b.x)>1.414214 || abs(a.y-b.y)>1.414214) return true;
    return separated(a,b,a.c,a.s)||separated(a,b,-a.s,a.c)||
           separated(a,b,b.c,b.s)||separated(a,b,-b.s,b.c);
}
int main(int argc,char**argv){
    double points=0;
    try {
        if(argc<4 || filesystem::file_size(argv[2])>32000000) throw 1;
        ifstream in(argv[1]),out(argv[2]),ref(argv[3]);
        int n; in>>n;
        double L; if(!(out>>L)||!isfinite(L)||L<=0) throw 1;
        vector<S>a; a.reserve(n);
        unordered_map<pair<double,double>,vector<int>,H> bins;
        for(int i=0;i<n;i++){
            double x,y,angle;
            if(!(out>>x>>y>>angle)||!isfinite(x)||!isfinite(y)||!isfinite(angle)||angle<0||angle>=180) throw 1;
            double t=angle*acos(-1)/180, c=cos(t),s=sin(t);
            double extent=.5*(abs(c)+abs(s));
            if(x-extent< -1e-7||y-extent< -1e-7||x+extent>L+1e-7||y+extent>L+1e-7) throw 1;
            S v{x,y,c,s};
            double bx=floor(x/1.5),by=floor(y/1.5);
            for(int dx=-1;dx<=1;dx++) for(int dy=-1;dy<=1;dy++){
                auto it=bins.find({bx+dx,by+dy});
                if(it!=bins.end()) for(int j:it->second) if(!okay(v,a[j])) throw 1;
            }
            a.push_back(v);bins[{bx,by}].push_back(i);
        }
        string extra;if(out>>extra) throw 1;
        int root=lround(sqrt(n));
        if(root*root==n) points=L<=sqrt(double(n))+1e-12 ? 100:0;
        else {double R; if(!(ref>>R)||R<=0) throw 1;
            double low=60*R/L;
            points=low<=60 ? low : min(100.0,60+log(R/L));}
    } catch(...) {points=0;}
    cout<<fixed<<setprecision(12)<<"POINTS "<<max(0.0,points)<<'\n';
}
