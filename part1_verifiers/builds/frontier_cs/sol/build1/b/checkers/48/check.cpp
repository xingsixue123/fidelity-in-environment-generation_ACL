#include "../common.h"
struct P{double x,y,z;};
int main(int argc,char**argv){
 if(argc!=4)reject();ifstream in(argv[1]);int n;if(!(in>>n)||n<2||n>1000000)reject();
 Scan o(argv[2]);vector<P> a(n);double rho=1;
 for(auto &p:a){p={o.real(),o.real(),o.real()};
  for(double t:{p.x,p.y,p.z})if(t< -1e-12||t>1+1e-12)reject();
  rho=min({rho,p.x,p.y,p.z,1-p.x,1-p.y,1-p.z});
 }
 o.finish();
 for(int i=0;i<n;i++)for(int j=0;j<i;j++){
  double x=a[i].x-a[j].x,y=a[i].y-a[j].y,z=a[i].z-a[j].z;
  rho=min(rho,0.5*sqrt(x*x+y*y+z*z));
 }
 Scan ref(argv[3],1024);double B=ref.real(),R=ref.real();ref.finish();
 if(R<=B+1e-15)award(rho+1e-18>=R?60:0);
 double low=60*max(0.0,(rho-B)/(R-B));
 award(low<=60?low:min(100.0,60+log(rho/R)));
}
