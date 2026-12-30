#include <bits/stdc++.h>
using namespace std;
int main(int argc,char**argv){
    ios::sync_with_stdio(false); cin.tie(nullptr);
    if(argc<3){cout<<"POINTS 0\n";return 0;}
    ifstream fin(argv[1]);
    long long n; if(!(fin>>n) || n<1){cout<<"POINTS 0\n";return 0;}
    ifstream fout(argv[2]);
    vector<double> xs(n),ys(n),zs(n);
    for(long long i=0;i<n;i++){
        if(!(fout>>xs[i]>>ys[i]>>zs[i])){cout<<"POINTS 0\n";return 0;}
        if(!isfinite(xs[i])||!isfinite(ys[i])||!isfinite(zs[i])){cout<<"POINTS 0\n";return 0;}
        const double eps=1e-12;
        if(xs[i] < -eps || xs[i] > 1.0+eps || ys[i] < -eps || ys[i] > 1.0+eps || zs[i] < -eps || zs[i] > 1.0+eps){
            cout<<"POINTS 0\n";return 0;
        }
    }
    string extra; if(fout>>extra){cout<<"POINTS 0\n";return 0;}
    double rho=1e100;
    for(long long i=0;i<n;i++){
        double d=min(min(xs[i],1.0-xs[i]),min(ys[i],1.0-ys[i]));
        d=min(d,min(zs[i],1.0-zs[i]));
        rho=min(rho,d);
    }
    for(long long i=0;i<n && rho>0;i++){
        for(long long j=i+1;j<n;j++){
            double dx=xs[i]-xs[j],dy=ys[i]-ys[j],dz=zs[i]-zs[j];
            double d=0.5*sqrt(dx*dx+dy*dy+dz*dz);
            if(d<rho) rho=d;
            if(rho<=0) break;
        }
    }
    double B=0,R=0;
    if(argc>=4){ ifstream fr(argv[3]); fr>>B>>R; }
    if(!(B>0) || !(R>0)){cout<<"POINTS 0\n";return 0;}
    double P;
    if(R<=B+1e-15){
        P = (rho + 1e-18 >= R) ? 60.0 : 0.0;
    } else {
        double L = 60.0*max(0.0,(rho-B)/(R-B));
        if(L<=60.0) P=L;
        else {
            if(R<=0){ P=0; }
            else P=min(100.0,60.0+log(rho/R));
        }
    }
    if(!isfinite(P)) P=0;
    P=max(0.0,min(100.0,P));
    cout<<setprecision(12)<<"POINTS "<<P<<"\n";
    return 0;
}
