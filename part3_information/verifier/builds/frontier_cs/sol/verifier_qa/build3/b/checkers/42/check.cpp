#include "../common.h"
struct Sq{double x,y,c,s;};
struct Key{long double x,y;bool operator==(const Key&o)const{return x==o.x&&y==o.y;}};
struct Hash{size_t operator()(const Key&k)const{return hash<long double>{}(k.x)^(hash<long double>{}(k.y)*0x9e3779b97f4a7c15ULL);}};
static bool overlap(const Sq&a,const Sq&b){
 double dx=b.x-a.x,dy=b.y-a.y,cs[4]={a.c,-a.s,b.c,-b.s},ss[4]={a.s,a.c,b.s,b.c};
 for(int z=0;z<4;++z){
  double ax=cs[z],ay=ss[z];
  double ha=0.5*(abs(ax*a.c+ay*a.s)+abs(-ax*a.s+ay*a.c));
  double hb=0.5*(abs(ax*b.c+ay*b.s)+abs(-ax*b.s+ay*b.c));
  if(ha+hb-abs(dx*ax+dy*ay)<=1e-7)return false;
 }
 return true;
}
int main(int argc,char**argv){
 if(argc<3)return finish(0);Scanner in(argv[1]),out(argv[2]);int n=rd(in);double L;
 if(!in.ok||n<1||!out.real(L)||L<0)return finish(0);
 map<int,double> s={{5,2.7072},{10,3.7071067811865475},{17,4.6756},{19,4.885618083164127},{26,5.621320343559643},{28,5.82842712474619},{29,5.9344},{44,7},{55,7.9871},{66,8.65685424949238},{67,8.707106781186548},{68,8.822875655532295},{74,9},{85,9.742640687119286},{89,9.949747468305834}};
 int t=n,mult=1;while(t>100){t=(t+3)/4;mult*=2;}
 // All official non-square tests terminate at one of the recorded values.
 double ref=s.count(t)?s[t]*mult:0;
 int root=(int)round(sqrt((double)n));bool square=1LL*root*root==n;
 if(!square&&ref<=0)return finish(0);
 vector<Sq> v;v.reserve(n);
 unordered_map<Key,vector<int>,Hash> cells;cells.reserve(n*2);
 for(int i=0;i<n;++i){
  double x,y,ang;if(!out.real(x)||!out.real(y)||!out.real(ang))return finish(0);
  if(ang<0||ang>=180)return finish(0);
  double rad=ang*(acos(-1.0)/180),c=cos(rad),ss=sin(rad),half=0.5*(abs(c)+abs(ss));
  if(x-half< -1e-7||y-half< -1e-7||x+half>L+1e-7||y+half>L+1e-7)return finish(0);
  Sq a{x,y,c,ss};
  long double gx=floorl((long double)x/2),gy=floorl((long double)y/2);
  for(int ix=-1;ix<=1;++ix)for(int iy=-1;iy<=1;++iy){
   long double xx=gx+ix,yy=gy+iy;
   auto it=cells.find({xx,yy});if(it==cells.end())continue;
   for(int j:it->second){const Sq&b=v[j];if(abs(x-b.x)<1.4142137&&abs(y-b.y)<1.4142137&&overlap(a,b))return finish(0);}
  }
  cells[{gx,gy}].push_back(i);v.push_back(a);
 }
 if(!out.end())return finish(0);
 if(square)return finish(L<=root+1e-12?100:0);
 double low=60*ref/L;
 return finish(low<=60?low:min(100.0,60+log(ref/L)));
}
