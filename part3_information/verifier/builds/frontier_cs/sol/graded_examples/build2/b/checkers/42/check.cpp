#include <bits/stdc++.h>
using namespace std;
struct S{double x,y,c,s,h;};
struct PairHash{
 size_t operator()(const pair<double,double>&p)const{
  return hash<double>{}(p.first)*0x9e3779b97f4a7c15ULL ^ hash<double>{}(p.second);
 }
};
int main(int argc,char**argv){
 double ans=0;
 try{
  if(argc!=4||filesystem::file_size(argv[2])>40000000)throw 1;
  ifstream in(argv[1]),out(argv[2]),ref(argv[3]);
  int n;if(!(in>>n)||n<1||n>100000)throw 1;
  double L;if(!(out>>L)||!isfinite(L)||L<1)throw 1;
  vector<S>a; a.reserve(n);
  unordered_map<pair<double,double>,vector<int>,PairHash> cells;cells.reserve(n*2);
  const double pi=acos(-1.0),eps=1e-7;
  for(int i=0;i<n;i++){
   double x,y,ang;if(!(out>>x>>y>>ang)||!isfinite(x)||!isfinite(y)||!isfinite(ang)||ang<0||ang>=180)throw 1;
   double c=cos(ang*pi/180),s=sin(ang*pi/180),h=(abs(c)+abs(s))/2;
   if(x-h< -eps||y-h< -eps||x+h>L+eps||y+h>L+eps)throw 1;
   S q{x,y,c,s,h};
   double ix=floor(x/1.5),iy=floor(y/1.5);
   for(int dx=-1;dx<=1;dx++)for(int dy=-1;dy<=1;dy++){
    auto it=cells.find({ix+dx,iy+dy});if(it==cells.end())continue;
    for(int j:it->second){
     const S &p=a[j];double vx=x-p.x,vy=y-p.y;
     if(abs(vx)>sqrt(2.0)+eps||abs(vy)>sqrt(2.0)+eps)continue;
     double axes[4][2]={{c,s},{-s,c},{p.c,p.s},{-p.s,p.c}};
     bool separate=false;
     for(auto &ax:axes){
      double proj=abs(vx*ax[0]+vy*ax[1]);
      double r1=(abs(c*ax[0]+s*ax[1])+abs(-s*ax[0]+c*ax[1]))/2;
      double r2=(abs(p.c*ax[0]+p.s*ax[1])+abs(-p.s*ax[0]+p.c*ax[1]))/2;
      if(proj>=r1+r2-eps){separate=true;break;}
     }
     if(!separate)throw 1;
    }
   }
   cells[{ix,iy}].push_back(i);a.push_back(q);
  }
  string extra;if(out>>extra)throw 1;
  int rt=sqrt(n);if(rt*rt==n)ans=L<=rt+1e-12?100:0;
  else{
   double R;if(!(ref>>R)||R<=0)throw 1;
   double low=60*R/L;
   ans=low<=60?low:min(100.0,60+log(R/L));
  }
 }catch(...){ans=0;}
 cout<<fixed<<setprecision(12)<<"POINTS "<<clamp(ans,0.0,100.0)<<'\n';
}
