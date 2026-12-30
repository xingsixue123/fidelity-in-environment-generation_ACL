#include <bits/stdc++.h>
using namespace std;
int main(int argc,char**argv){
 double ans=0;
 try{
  if(argc!=4)throw 1;
  if(filesystem::file_size(argv[2])>40000000)throw 1;
  ifstream in(argv[1]),out(argv[2]),ref(argv[3]);
  int n; if(!(in>>n)||n<2||n>1000000)throw 1;
  double B,R; if(!(ref>>B>>R)||!isfinite(B)||!isfinite(R))throw 1;
  vector<array<double,3>> c(n);double rho=1;
  for(auto &p:c)for(double &v:p){
   if(!(out>>v)||!isfinite(v)||v< -1e-12||v>1+1e-12)throw 1;
   rho=min(rho,min(v,1-v));
  }
  string extra;if(out>>extra)throw 1;
  double sq=4*rho*rho;
  for(int i=0;i<n;i++)for(int j=0;j<i;j++){
   double d=0;
   for(int k=0;k<3;k++)d+=(c[i][k]-c[j][k])*(c[i][k]-c[j][k]);
   sq=min(sq,d);
  }
  rho=min(rho,sqrt(sq)/2);
  if(R<=B+1e-15)ans=(rho+1e-18>=R)?60:0;
  else{
   double L=60*max(0.0,(rho-B)/(R-B));
   ans=L<=60?L:min(100.0,60+log(rho/R));
  }
 }catch(...){ans=0;}
 cout<<setprecision(12)<<fixed<<"POINTS "<<clamp(ans,0.0,100.0)<<'\n';
}
