#include "common.hpp"
int main(int argc,char**argv){
    if(argc<3){points(0);return 0;} ifstream f(argv[1]); int n;f>>n;Tokens t(argv[2]);
    struct P{double x,y,z;};vector<P> p(n);double rho=1;
    for(auto &q:p){if(!t.real(q.x)||!t.real(q.y)||!t.real(q.z)){points(0);return 0;}for(double a:{q.x,q.y,q.z}){if(a< -1e-12||a>1+1e-12){points(0);return 0;}rho=min(rho,min(a,1-a));}}
    if(!t.end()){points(0);return 0;}
    for(int i=0;i<n;i++)for(int j=i+1;j<n;j++){double dx=p[i].x-p[j].x,dy=p[i].y-p[j].y,dz=p[i].z-p[j].z;rho=min(rho,0.5*sqrt(dx*dx+dy*dy+dz*dz));}
    int c=1;while((long long)c*c*c<n)c++;
    double B=round((1./(2*c))*1e12)/1e12;
    double R=round(pow(4*sqrt(2.)*n,-1./3)*1e12)/1e12;
    if(R<=B+1e-15){points(rho+1e-18>=R?60:0);return 0;}
    double low=60*max(0.,(rho-B)/(R-B));
    points(low<=60?low:min(100.,60+log(rho/R)));
}
