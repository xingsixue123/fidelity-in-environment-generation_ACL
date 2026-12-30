#include "common.hpp"
double check(int argc,char **argv){
    require(argc==4);Reader in(argv[1]),out(argv[2]),ref(argv[3]);int n=in.integer(2,1000);double R=ref.real();require(R>0);
    double claim=out.real();require(claim>=0);vector<array<double,3>>a(n);
    for(auto &v:a){double norm=0;for(double &x:v){x=out.real();require(abs(x)<=1.000000002);norm+=x*x;}require(norm<=1+1e-9);}
    out.end();double dist2=4.1;
    for(int i=0;i<n;i++)for(int j=0;j<i;j++){double d=0;for(int k=0;k<3;k++){double x=a[i][k]-a[j][k];d+=x*x;}dist2=min(dist2,d);}
    double actual=sqrt(dist2);require(abs(actual-claim)<=1e-6*max({1.0,abs(actual),abs(claim)}));
    double low=60*claim/R;return low<=60?low:min(100.0,60+log(claim/R));
}
int main(int argc,char **argv){try{points(check(argc,argv));}catch(...){points(0);}}
