#include "../common.hpp"
struct Sq{double x,y,c,s,h;};
struct KeyHash { size_t operator()(const pair<double,double>&p) const {
    size_t a=hash<double>{}(p.first),b=hash<double>{}(p.second);
    return a^(b+0x9e3779b97f4a7c15ULL+(a<<6)+(a>>2));
}};
bool separate(const Sq&a,const Sq&b,double ux,double uy){
    double d=fabs((a.x-b.x)*ux+(a.y-b.y)*uy);
    double ra=.5*(fabs(a.c*ux+a.s*uy)+fabs(-a.s*ux+a.c*uy));
    double rb=.5*(fabs(b.c*ux+b.s*uy)+fabs(-b.s*ux+b.c*uy));
    return d-ra-rb>=-1e-7;
}
int main(int argc,char**argv){try{
    if(argc!=4)return report(0);Scan in(argv[1]),out(argv[2],10'000'000),ref(argv[3],100);
    int n=in.integer();double L=out.real();if(L<=0)return report(0);
    vector<Sq>a(n);constexpr double pi=3.14159265358979323846;
    for(auto &p:a){p.x=out.real();p.y=out.real();double deg=out.real();
        if(deg<0||deg>=180)return report(0);
        double ang=deg*pi/180;p.c=cos(ang);p.s=sin(ang);p.h=.5*(fabs(p.c)+fabs(p.s));
        if(p.x-p.h < -1e-7 || p.y-p.h < -1e-7 || p.x+p.h>L+1e-7 || p.y+p.h>L+1e-7)return report(0);
    }out.end();
    unordered_map<pair<double,double>,vector<int>,KeyHash> grid;grid.reserve(n*2);
    for(int i=0;i<n;i++){
        double bx=floor(a[i].x/2),by=floor(a[i].y/2);
        for(int dx=-1;dx<=1;dx++)for(int dy=-1;dy<=1;dy++){
            auto it=grid.find({bx+dx,by+dy});if(it==grid.end())continue;
            for(int j:it->second){
                if(fabs(a[i].x-a[j].x)>sqrt(2.0)+2e-7||fabs(a[i].y-a[j].y)>sqrt(2.0)+2e-7)continue;
                if(!separate(a[i],a[j],a[i].c,a[i].s)&&
                   !separate(a[i],a[j],-a[i].s,a[i].c)&&
                   !separate(a[i],a[j],a[j].c,a[j].s)&&
                   !separate(a[i],a[j],-a[j].s,a[j].c))return report(0);
            }
        }
        grid[{bx,by}].push_back(i);
    }
    int root=llround(sqrt((double)n));if(root*root==n)return report(L<=root+1e-12?100:0);
    double s=ref.real();ref.end();if(s<=0)return report(0);
    return report(minScore(L,s,60*s/L));
}catch(...){return report(0);}}
