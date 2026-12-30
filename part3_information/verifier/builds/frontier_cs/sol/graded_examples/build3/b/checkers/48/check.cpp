#include "../common.h"
struct P{double x,y,z;};
int main(int argc,char**argv){
 if(argc<4){points(0);return 0;}ifstream in(argv[1]),ref(argv[3]);int n;if(!(in>>n)||n<2||n>1000000){points(0);return 0;}
 double B,R;if(!(ref>>B>>R)||B<0||R<=0){points(0);return 0;}
 Tokens o(argv[2]);vector<P> p;p.reserve(n);double rho=1;
 for(int i=0;i<n;i++){
  double x,y,z;if(!o.real(x)||!o.real(y)||!o.real(z)){points(0);return 0;}
  if(x< -1e-12||x>1+1e-12||y< -1e-12||y>1+1e-12||z< -1e-12||z>1+1e-12){points(0);return 0;}
  x=clamp(x,0.0,1.0);y=clamp(y,0.0,1.0);z=clamp(z,0.0,1.0);
  rho=min({rho,x,y,z,1-x,1-y,1-z});p.push_back({x,y,z});
 }
 if(!o.end()){points(0);return 0;}
 double d2=4*rho*rho;
 for(int i=0;i<n;i++)for(int j=0;j<i;j++){
  double x=p[i].x-p[j].x,y=p[i].y-p[j].y,z=p[i].z-p[j].z;double d=x*x+y*y+z*z;if(d<d2)d2=d;
 }
 rho=min(rho,sqrt(d2)/2);
 if(R<=B+1e-15){points(rho+1e-18>=R?60:0);return 0;}
 double low=60*max(0.0,(rho-B)/(R-B));points(maxscore(rho,R,low));
}
