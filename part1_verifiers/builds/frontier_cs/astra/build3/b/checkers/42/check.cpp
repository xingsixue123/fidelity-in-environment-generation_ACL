#include "common.h"
struct Square { long double x,y,c,s; };
bool separated(const Square& a,const Square& b) {
    long double dx=b.x-a.x,dy=b.y-a.y;
    for(auto [ux,uy]: {pair<long double,long double>{a.c,a.s},{-a.s,a.c},{b.c,b.s},{-b.s,b.c}}) {
        long double ra=(fabsl(ux*a.c+uy*a.s)+fabsl(-ux*a.s+uy*a.c))/2;
        long double rb=(fabsl(ux*b.c+uy*b.s)+fabsl(-ux*b.s+uy*b.c))/2;
        if(fabsl(dx*ux+dy*uy)>=ra+rb-1e-7L)return true;
    }
    return false;
}
int main(int argc,char** argv) { return checked_main(argc,argv,[](Reader& in,Reader& out,const char* path) -> long double {
    int n=in.integer(1,100000);double ld=out.real();require(ld>0);
    long double side=ld;vector<Square> sq;sq.reserve(n);
    const long double pi=acosl(-1.L);
    for(int i=0;i<n;++i) {
        long double x=out.real(),y=out.real(),angle=out.real();
        require(angle>=0 && angle<180);
        long double c=cosl(angle*pi/180),s=sinl(angle*pi/180),extent=(fabsl(c)+fabsl(s))/2;
        // Subtract the center from the boundary first: this remains sound
        // even for huge finite coordinates whose ulp exceeds a unit square.
        require(x>=extent-1e-7L && y>=extent-1e-7L && side-x>=extent-1e-7L && side-y>=extent-1e-7L);
        sq.push_back({x,y,c,s});
    }
    out.finish();
    sort(sq.begin(),sq.end(),[](const Square& a,const Square& b){return a.x<b.x;});
    set<pair<long double,int>> active;int left=0;
    for(int i=0;i<n;++i) {
        while(left<i && sq[i].x-sq[left].x>2){active.erase({sq[left].y,left});++left;}
        for(auto it=active.lower_bound({sq[i].y-2,-1});it!=active.end() && it->first<=sq[i].y+2;++it)
            require(separated(sq[i],sq[it->second]));
        active.emplace(sq[i].y,i);
    }
    int root=(int)sqrtl(n);
    if(root*root==n)return side<=root+1e-12L ? 100 : 0;
    Reader ref(path);long double comparison=ref.real();ref.finish();require(comparison>0);
    return min_score(side,comparison);
}); }
