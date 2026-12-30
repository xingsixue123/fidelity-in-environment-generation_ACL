#include "common.hpp"
struct Square{double x,y,c,s,h;};
struct Cell{double x,y;bool operator==(const Cell&o)const{return x==o.x&&y==o.y;}};
struct Hash{
 static uint64_t mix(uint64_t v){v+=0x9e3779b97f4a7c15ULL;v=(v^(v>>30))*0xbf58476d1ce4e5b9ULL;v=(v^(v>>27))*0x94d049bb133111ebULL;return v^(v>>31);}
 size_t operator()(const Cell &v)const {static const uint64_t seed=chrono::steady_clock::now().time_since_epoch().count();uint64_t x,y;double a=v.x==0?0:v.x,b=v.y==0?0:v.y;memcpy(&x,&a,8);memcpy(&y,&b,8);return mix(x+seed)^mix(y+mix(seed));}
};
bool disjoint(const Square&a,const Square&b){
 double dx=a.x-b.x,dy=a.y-b.y;
 if(abs(dx)>a.h+b.h||abs(dy)>a.h+b.h)return true;
 const double axes[4][2]={{a.c,a.s},{-a.s,a.c},{b.c,b.s},{-b.s,b.c}};
 for(auto &v:axes){double ra=.5*(abs(v[0]*a.c+v[1]*a.s)+abs(-v[0]*a.s+v[1]*a.c));double rb=.5*(abs(v[0]*b.c+v[1]*b.s)+abs(-v[0]*b.s+v[1]*b.c));if(abs(dx*v[0]+dy*v[1])>=ra+rb-1e-7)return true;}return false;
}
int main(int argc,char**argv){return checked_main(argc,argv,[](char**p){
 Reader in(p[1]),out(p[2]);int n=in.bounded(1,100000);double L=out.real();require(L>0);vector<Square>a; a.reserve(n);unordered_map<Cell,vector<int>,Hash> buckets;buckets.reserve(2*n);
 for(int i=0;i<n;i++){
  double x=out.real(),y=out.real(),angle=out.real();require(angle>=0&&angle<180);double theta=angle*(acos(-1.0)/180);Square s{x,y,cos(theta),sin(theta),0};s.h=.5*(abs(s.c)+abs(s.s));
  require(x>=s.h-1e-7&&y>=s.h-1e-7&&L-x>=s.h-1e-7&&L-y>=s.h-1e-7);
  Cell key{floor(x/2),floor(y/2)};
  for(int dx=-1;dx<=1;dx++)for(int dy=-1;dy<=1;dy++){auto it=buckets.find({key.x+dx,key.y+dy});if(it!=buckets.end())for(int j:it->second)require(disjoint(s,a[j]));}
  auto &bucket=buckets[key];require(bucket.size()<16);bucket.push_back(i);a.push_back(s);
 }out.end();int q=(int)sqrt(n);if(q*q==n)return L<=q+1e-12?100.0:0.0;
 Reader ref(p[3]);double s=ref.real();require(s>0);double low=60*s/L;return low<=60?low:upper(s/L);
 });}
