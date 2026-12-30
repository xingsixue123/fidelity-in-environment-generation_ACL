#include "../common.hpp"
GUARD int main(int argc,char**argv){
 if(argc!=4)return finish(0);ifstream in(argv[1]);int n;in>>n;Reader r(argv[2]);vector<array<double,3>> a(n);double rho=1;
 for(auto &p:a)for(int j=0;j<3;j++){if(!r.real(p[j])||p[j]<-1e-12||p[j]>1+1e-12)return finish(0);rho=min({rho,p[j],1-p[j]});}if(!r.done())return finish(0);
 for(int i=0;i<n;i++)for(int j=0;j<i;j++){double s=0;for(int k=0;k<3;k++)s+=(a[i][k]-a[j][k])*(a[i][k]-a[j][k]);rho=min(rho,.5*sqrt(s));if(rho<=0)return finish(0);}
 ifstream ref(argv[3]);double B,R;if(!(ref>>B>>R)||B<0||R<=B+1e-15){if(!(R>0))return finish(0);return finish(rho+1e-18>=R?60:0);}return finish(maximize(rho,R,60*max(0.0,(rho-B)/(R-B))));
} ENDGUARD
