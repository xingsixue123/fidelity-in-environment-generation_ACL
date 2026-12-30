#include "../common.h"
int main(int argc,char**argv){
 if(argc<3)return finish(0);Scanner in(argv[1]),out(argv[2]);int n=rd(in);
 if(!in.ok||n<2)return finish(0);
 struct P{double x,y,z;};vector<P> v(n);double wall=1;
 for(auto &p:v){
  if(!out.real(p.x)||!out.real(p.y)||!out.real(p.z))return finish(0);
  if(p.x< -1e-12||p.x>1+1e-12||p.y< -1e-12||p.y>1+1e-12||p.z< -1e-12||p.z>1+1e-12)return finish(0);
  wall=min({wall,p.x,p.y,p.z,1-p.x,1-p.y,1-p.z});
 }
 if(!out.end())return finish(0);
 double sq=4;for(int i=0;i<n;++i)for(int j=0;j<i;++j){double dx=v[i].x-v[j].x,dy=v[i].y-v[j].y,dz=v[i].z-v[j].z;sq=min(sq,dx*dx+dy*dy+dz*dz);}
 double rho=min(wall,0.5*sqrt(sq));
 int side=1;while(1LL*side*side*side<n)++side;
 double B=round((0.5/side)*1e12)/1e12;
 double R=round(pow(4*sqrt(2.0)*n,-1.0/3)*1e12)/1e12;
 if(R<=B+1e-15)return finish(rho+1e-18>=R?60:0);
 double low=60*max(0.0,(rho-B)/(R-B));
 return finish(low<=60?low:min(100.0,60+log(rho/R)));
}
