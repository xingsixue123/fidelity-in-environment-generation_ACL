#include <bits/stdc++.h>
using namespace std;
struct Sq{double x,y,ux,uy,vx,vy,h;};
struct Key{long double x,y;bool operator==(const Key&b)const{return x==b.x&&y==b.y;}};
struct Hash{size_t operator()(const Key&k)const{return hash<long double>{}(k.x)^(hash<long double>{}(k.y)+0x9e3779b97f4a7c15ULL+(hash<long double>{}(k.x)<<6));}};
bool separated(const Sq&a,const Sq&b){
 double dx=b.x-a.x,dy=b.y-a.y;
 double axes[4][2]={{a.ux,a.uy},{a.vx,a.vy},{b.ux,b.uy},{b.vx,b.vy}};
 for(auto&z:axes){double ax=z[0],ay=z[1];double ra=.5*(abs(a.ux*ax+a.uy*ay)+abs(a.vx*ax+a.vy*ay));double rb=.5*(abs(b.ux*ax+b.uy*ay)+abs(b.vx*ax+b.vy*ay));
  if(abs(dx*ax+dy*ay)-ra-rb>=-1e-7)return true;}
 return false;
}
int main(int argc,char**argv){
 double P=0;
 try{
 if(argc<4||filesystem::file_size(argv[2])>16000000)throw 1;
 ifstream in(argv[1]),out(argv[2]),ref(argv[3]);int n;if(!(in>>n)||n<1||n>100000)throw 1;
 double L;if(!(out>>L)||!isfinite(L)||L<=0)throw 1;
 vector<Sq> q;q.reserve(n);unordered_map<Key,vector<int>,Hash> cells;cells.reserve(n*2);
 const double pi=acos(-1);
 for(int i=0;i<n;i++){
  double x,y,ang;if(!(out>>x>>y>>ang)||!isfinite(x)||!isfinite(y)||!isfinite(ang)||ang<0||ang>=180)throw 1;
  double a=ang*pi/180,ux=cos(a),uy=sin(a),vx=-uy,vy=ux,h=.5*(abs(ux)+abs(vx));
  if(x-h< -1e-7||y-h< -1e-7||x+h>L+1e-7||y+h>L+1e-7)throw 1;
  Sq s{x,y,ux,uy,vx,vy,h};
  Key k{floorl((long double)x/2),floorl((long double)y/2)};
  for(int dx=-1;dx<=1;dx++)for(int dy=-1;dy<=1;dy++){
   Key kk{k.x+dx,k.y+dy};auto it=cells.find(kk);if(it==cells.end())continue;
   for(int j:it->second){auto &b=q[j];if(abs(x-b.x)>h+b.h+1e-7||abs(y-b.y)>h+b.h+1e-7)continue;if(!separated(s,b))throw 1;}
  }
  q.push_back(s);cells[k].push_back(i);
 }
 string extra;if(out>>extra)throw 1;
 int root=lround(sqrt((double)n));if(root*root==n)P=L<=root+1e-12?100:0;
 else {double S;if(!(ref>>S)||S<=0)throw 1;double low=60*S/L;P=low<=60?low:min(100.0,60+log(S/L));}
 }catch(...){P=0;}
 cout<<setprecision(15)<<"POINTS "<<clamp(P,0.0,100.0)<<'\n';
}
