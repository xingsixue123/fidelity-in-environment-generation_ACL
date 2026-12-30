#include <bits/stdc++.h>
using namespace std;
int main(int argc,char**argv){
    if(argc<3){ printf("POINTS 0\n"); return 0; }
    ifstream in(argv[1]);
    long long n;
    if(!(in>>n) || n<1){ printf("POINTS 0\n"); return 0; }
    ifstream out(argv[2]);
    vector<double> X(n),Y(n),Z(n);
    for(long long i=0;i<n;i++){
        if(!(out>>X[i]>>Y[i]>>Z[i])){ printf("POINTS 0\n"); return 0; }
        if(!isfinite(X[i])||!isfinite(Y[i])||!isfinite(Z[i])){ printf("POINTS 0\n"); return 0; }
        if(X[i]<-1e-12 || X[i]>1+1e-12 || Y[i]<-1e-12 || Y[i]>1+1e-12 || Z[i]<-1e-12 || Z[i]>1+1e-12){ printf("POINTS 0\n"); return 0; }
        X[i]=min(1.0,max(0.0,X[i])); Y[i]=min(1.0,max(0.0,Y[i])); Z[i]=min(1.0,max(0.0,Z[i]));
    }
    string extra;
    if(out>>extra){ printf("POINTS 0\n"); return 0; }
    double face=1e300;
    for(long long i=0;i<n;i++){
        double d=min({X[i],1.0-X[i],Y[i],1.0-Y[i],Z[i],1.0-Z[i]});
        face=min(face,d);
    }
    double rho=face;
    for(long long i=0;i<n;i++){
        for(long long j=i+1;j<n;j++){
            double dx=X[i]-X[j], dy=Y[i]-Y[j], dz=Z[i]-Z[j];
            double d=sqrt(dx*dx+dy*dy+dz*dz);
            rho=min(rho,0.5*d);
        }
    }
    double B=0,R=0;
    if(argc>=4){
        ifstream rf(argv[3]);
        if(!(rf>>B>>R)){ B=0;R=0; }
    }
    double P;
    if(R <= B + 1e-15){
        P = (rho + 1e-18 >= R) ? 60.0 : 0.0;
    } else {
        double L=60.0*max(0.0,(rho-B)/(R-B));
        if(L<=60.0) P=L;
        else { double r=rho/R; P=min(100.0,60.0+log(r)); }
    }
    if(P<0)P=0;
    if(P>100)P=100;
    printf("POINTS %.12f\n",P);
    return 0;
}
