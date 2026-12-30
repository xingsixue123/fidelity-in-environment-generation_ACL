#include "../common.hpp"
struct P {double x,y,z;};
int main(int argc,char**argv){
    if(argc!=4){points(0);return 0;}ifstream in(argv[1]),ref(argv[3]);int n;double B,R;
    if(!(in>>n)||!(ref>>B>>R)||B<0||R<=0){points(0);return 0;}
    Reader out(argv[2]);vector<P>a(n);double rho=1;
    for(auto&p:a){if(!out.real(p.x)||!out.real(p.y)||!out.real(p.z)){points(0);return 0;}
        for(double v:{p.x,p.y,p.z})if(v< -1e-12||v>1+1e-12){points(0);return 0;}
        rho=min({rho,p.x,p.y,p.z,1-p.x,1-p.y,1-p.z});
    }
    if(!out.done()){points(0);return 0;}
    double d2=4*rho*rho;
    for(int i=0;i<n;i++)for(int j=0;j<i;j++){double dx=a[i].x-a[j].x,dy=a[i].y-a[j].y,dz=a[i].z-a[j].z;d2=min(d2,dx*dx+dy*dy+dz*dz);}
    rho=min(rho,sqrt(max(0.0,d2))/2);
    if(R<=B+1e-15){points(rho+1e-18>=R?60:0);return 0;}
    double low=60*max(0.0,(rho-B)/(R-B));points(maxscore(rho,R,low));
}
