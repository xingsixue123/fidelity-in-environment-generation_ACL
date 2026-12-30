#include <bits/stdc++.h>
using namespace std;
int main(int argc,char**argv){
    double points=0;
    try {
        if(argc<4 || filesystem::file_size(argv[2])>32000000) throw 1;
        ifstream in(argv[1]),out(argv[2]),ref(argv[3]);
        int n; in>>n;
        vector<array<double,3>> a(n);
        double rho=1;
        for(auto &p:a) for(double &x:p){
            if(!(out>>x) || !isfinite(x) || x< -1e-12 || x>1+1e-12) throw 1;
            rho=min(rho,min(x,1-x));
        }
        string extra; if(out>>extra) throw 1;
        double d2=numeric_limits<double>::infinity();
        for(int i=0;i<n;i++) for(int j=0;j<i;j++){
            double x=a[i][0]-a[j][0],y=a[i][1]-a[j][1],z=a[i][2]-a[j][2];
            d2=min(d2,x*x+y*y+z*z);
        }
        rho=max(0.0,min(rho,0.5*sqrt(d2)));
        double B,R; if(!(ref>>B>>R) || R<=0) throw 1;
        if(R<=B+1e-15) points=rho+1e-18>=R ? 60:0;
        else { double low=60*max(0.0,(rho-B)/(R-B));
            points=low<=60 ? low : min(100.0,60+log(rho/R)); }
    } catch(...) {points=0;}
    cout<<fixed<<setprecision(12)<<"POINTS "<<max(0.0,points)<<'\n';
}
