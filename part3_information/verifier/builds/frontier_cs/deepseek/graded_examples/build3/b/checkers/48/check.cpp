#include <bits/stdc++.h>
using namespace std;
int main(int argc,char**argv){
    if(argc<4){printf("POINTS 0\n");return 0;}
    ios::sync_with_stdio(false); cin.tie(nullptr);
    ifstream fin(argv[1]); long long n; if(!(fin>>n) || n<1){printf("POINTS 0\n");return 0;}
    ifstream fo(argv[2]);
    vector<double> x(n),y(n),z(n);
    for(long long i=0;i<n;i++){
        if(!(fo>>x[i]>>y[i]>>z[i])){printf("POINTS 0\n");return 0;}
        if(!isfinite(x[i])||!isfinite(y[i])||!isfinite(z[i])){printf("POINTS 0\n");return 0;}
        const double T=1e-12;
        if(x[i]<-T||x[i]>1+T||y[i]<-T||y[i]>1+T||z[i]<-T||z[i]>1+T){printf("POINTS 0\n");return 0;}
    }
    string extra; if(fo>>extra){printf("POINTS 0\n");return 0;}
    double rho=1e100;
    for(long long i=0;i<n;i++){
        rho=min(rho,x[i]); rho=min(rho,1.0-x[i]);
        rho=min(rho,y[i]); rho=min(rho,1.0-y[i]);
        rho=min(rho,z[i]); rho=min(rho,1.0-z[i]);
    }
    for(long long i=0;i<n;i++){
        for(long long j=i+1;j<n;j++){
            double dx=x[i]-x[j],dy=y[i]-y[j],dz=z[i]-z[j];
            double d=sqrt(dx*dx+dy*dy+dz*dz);
            rho=min(rho,0.5*d);
        }
    }
    long long k=1; while(k*k*k<n) k++;
    double B=0.5/(double)k;
    double R=pow(1.0/(4.0*sqrt(2.0)*(double)n),1.0/3.0);
    double P;
    if(R<=B+1e-15){
        P=(rho+1e-18>=R)?60.0:0.0;
    } else {
        double L=60.0*max(0.0,(rho-B)/(R-B));
        if(L<=60.0) P=L;
        else P=min(100.0,60.0+log(rho/R));
    }
    if(P<0)P=0; if(P>100)P=100;
    printf("POINTS %.10f\n",P);
    return 0;
}
