#include "../common.hpp"
struct Square {double x,y,c,s,h;};
static bool separate(const Square&a,const Square&b){
    double dx=b.x-a.x,dy=b.y-a.y;
    auto gap=[&](double ux,double uy){
        double ra=.5*(abs(ux*a.c+uy*a.s)+abs(-ux*a.s+uy*a.c));
        double rb=.5*(abs(ux*b.c+uy*b.s)+abs(-ux*b.s+uy*b.c));
        return abs(dx*ux+dy*uy)-ra-rb;
    };
    return gap(a.c,a.s)>=-1e-7 || gap(-a.s,a.c)>=-1e-7 || gap(b.c,b.s)>=-1e-7 || gap(-b.s,b.c)>=-1e-7;
}
int main(int argc,char**argv){
    if(argc!=4){points(0);return 0;}ifstream in(argv[1]),ref(argv[3]);int n;double sref;
    if(!(in>>n)||!(ref>>sref)||sref<=0){points(0);return 0;}
    Reader out(argv[2]);double L;if(!out.real(L)||L<=0){points(0);return 0;}
    vector<Square>a(n);const double PI=acos(-1.0);
    for(auto&p:a){double ang;if(!out.real(p.x)||!out.real(p.y)||!out.real(ang)||ang<0||ang>=180){points(0);return 0;}
        p.c=cos(ang*PI/180);p.s=sin(ang*PI/180);p.h=.5*(abs(p.c)+abs(p.s));
        if(p.x-p.h< -1e-7||p.y-p.h< -1e-7||p.x+p.h>L+1e-7||p.y+p.h>L+1e-7){points(0);return 0;}
    }
    if(!out.done()){points(0);return 0;}
    vector<int> order(n);iota(order.begin(),order.end(),0);
    sort(order.begin(),order.end(),[&](int i,int j){return a[i].x<a[j].x;});
    multiset<pair<double,int>> active;
    int left=0;double reach=sqrt(2.0)+2e-7;
    for(int ii=0;ii<n;ii++){
        int i=order[ii];
        while(left<ii&&a[i].x-a[order[left]].x>reach){int j=order[left++];active.erase(active.find({a[j].y,j}));}
        auto it=active.lower_bound({a[i].y-reach,-1});
        while(it!=active.end()&&it->first<=a[i].y+reach){if(!separate(a[i],a[it->second])){points(0);return 0;}++it;}
        active.insert({a[i].y,i});
    }
    int root=(int)llround(sqrt((double)n));
    if(root*root==n){points(L<=root+1e-12?100:0);return 0;}
    points(minscore(L,sref,60*sref/L));
}
