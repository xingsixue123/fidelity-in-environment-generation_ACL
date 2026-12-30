#include "../common.h"
struct Square{double x,y,c,s,h;};
static bool disjoint(const Square&a,const Square&b){
 double dx=b.x-a.x,dy=b.y-a.y;
 if(abs(dx)>a.h+b.h+1e-7||abs(dy)>a.h+b.h+1e-7)return true;
 double axes[4][2]={{a.c,a.s},{-a.s,a.c},{b.c,b.s},{-b.s,b.c}};
 for(auto &q:axes){
  double ax=q[0],ay=q[1];
  double ra=.5*(abs(ax*a.c+ay*a.s)+abs(-ax*a.s+ay*a.c));
  double rb=.5*(abs(ax*b.c+ay*b.s)+abs(-ax*b.s+ay*b.c));
  if(abs(dx*ax+dy*ay)>=ra+rb-1e-7)return true;
 }
 return false;
}
int main(int argc,char**argv){
 if(argc<4){points(0);return 0;}ifstream in(argv[1]),ref(argv[3]);int n;if(!(in>>n)){points(0);return 0;}
 Tokens o(argv[2]);double L;if(!o.real(L)||L<0){points(0);return 0;}
 vector<Square> v;v.reserve(n);map<pair<double,double>,vector<int>> grid;
 for(int i=0;i<n;i++){
  double x,y,ang;if(!o.real(x)||!o.real(y)||!o.real(ang)||ang<0||ang>=180){points(0);return 0;}
  double a=ang*acos(-1)/180,c=cos(a),s=sin(a),h=(abs(c)+abs(s))/2;
  if(x-h< -1e-7||y-h< -1e-7||x+h>L+1e-7||y+h>L+1e-7){points(0);return 0;}
  Square z{x,y,c,s,h};double gx=floor(x/1.5),gy=floor(y/1.5);
  for(int dx=-1;dx<=1;dx++)for(int dy=-1;dy<=1;dy++){
   auto it=grid.find({gx+dx,gy+dy});if(it==grid.end())continue;
   for(int j:it->second)if(!disjoint(z,v[j])){points(0);return 0;}
  }
  grid[{gx,gy}].push_back(i);v.push_back(z);
 }
 if(!o.end()){points(0);return 0;}
 int rt=round(sqrt((double)n));if(rt*rt==n){points(L<=sqrt((double)n)+1e-12?100:0);return 0;}
 double target;if(!(ref>>target)||target<=0){points(0);return 0;}
 points(minscore(L,target,60*target/L));
}
