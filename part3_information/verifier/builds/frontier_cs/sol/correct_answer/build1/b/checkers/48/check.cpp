#include "../common.hpp"
struct P{double x,y,z;};
int main(int argc,char**argv){try{
    if(argc!=4)return report(0);Scan in(argv[1]),out(argv[2],500'000),ref(argv[3],100);
    int n=in.integer();vector<P>a(n);double rad=1;
    for(auto &p:a){p.x=out.real();p.y=out.real();p.z=out.real();
        for(double v:{p.x,p.y,p.z}){if(v < -1e-12 || v > 1+1e-12)return report(0);rad=min({rad,v,1-v});}}
    out.end();double pair2=4*rad*rad;
    for(int i=0;i<n;i++)for(int j=0;j<i;j++){
        double dx=a[i].x-a[j].x,dy=a[i].y-a[j].y,dz=a[i].z-a[j].z;
        pair2=min(pair2,dx*dx+dy*dy+dz*dz);
    }
    rad=min(rad,0.5*sqrt(pair2));
    double B=ref.real(),R=ref.real();ref.end();if(B<0||R<=0)return report(0);
    if(R<=B+1e-15)return report(rad+1e-18>=R?60:0);
    double low=60*max(0.0,(rad-B)/(R-B));return report(maxScore(rad,R,low));
}catch(...){return report(0);}}
