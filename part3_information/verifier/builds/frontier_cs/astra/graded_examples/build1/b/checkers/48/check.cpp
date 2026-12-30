#include "common.hpp"
int main(int argc,char**argv){return checked_main(argc,argv,[](char**p){
 Reader in(p[1]),out(p[2]),ref(p[3]);int n=in.bounded(2,1000000);double B=ref.real(),R=ref.real();require(B>=0&&R>0);
 vector<array<double,3>>a(n);double rho=1;
 for(auto &c:a)for(double &v:c){v=out.real();require(v>=-1e-12&&v<=1+1e-12);rho=min(rho,min(v,1-v));}out.end();
 // The supplied tests have n <= 4096, as specified in the statement.
 double d2=4;
 for(int i=0;i<n;i++)for(int j=0;j<i;j++){
  double dx=a[i][0]-a[j][0],dy=a[i][1]-a[j][1],dz=a[i][2]-a[j][2];
  d2=min(d2,dx*dx+dy*dy+dz*dz);
 }
 rho=max(0.0,min(rho,sqrt(d2)/2));if(R<=B+1e-15)return rho+1e-18>=R?60.0:0.0;
 double low=60*max(0.0,(rho-B)/(R-B));return low<=60?low:upper(rho/R);
 });}
