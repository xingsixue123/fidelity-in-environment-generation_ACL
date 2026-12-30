#include <bits/stdc++.h>
using namespace std;
int main(int argc,char**argv){
    if(argc<3){ printf("POINTS 0\n"); return 0; }
    ifstream in(argv[1]);
    long long n;
    if(!(in>>n) || n<1 || n>1000000){ printf("POINTS 0\n"); return 0; }
    ifstream out(argv[2]);
    vector<int> f(n+1);
    for(long long i=1;i<=n;i++){
        long long x; if(!(out>>x)){ printf("POINTS 0\n"); return 0; }
        if(x!=1 && x!=-1){ printf("POINTS 0\n"); return 0; }
        f[i]=(int)x;
    }
    string extra;
    if(out>>extra){ printf("POINTS 0\n"); return 0; }
    if(f[1]!=1){ printf("POINTS 0\n"); return 0; }
    vector<int> spf(n+1);
    for(long long i=2;i<=n;i++) spf[i]=(int)i;
    for(long long i=2;i*i<=n;i++) if(spf[i]==i){
        for(long long j=i*i;j<=n;j+=i) if(spf[j]==j) spf[j]=(int)i;
    }
    for(long long i=2;i<=n;i++){
        int p=spf[i];
        if((long long)f[i] != (long long)f[p]*f[i/p]){ printf("POINTS 0\n"); return 0; }
    }
    long long s=0, M=0;
    for(long long i=1;i<=n;i++){
        s+=f[i];
        long long ab= llabs(s);
        if(ab>M) M=ab;
    }
    double R=7.0;
    if(argc>=4){
        ifstream rf(argv[3]);
        if(!(rf>>R)) R=7.0;
    }
    if(!(R>0)) R=1.0;
    double x=(double)M;
    double P;
    if(x<=0){
        P=100.0;
    } else {
        double L=60.0*R/x;
        if(L<=60.0){
            P=L;
        } else {
            double r=R/x;
            P=60.0+log(r);
            if(P>100.0)P=100.0;
        }
    }
    if(P<0)P=0;
    if(P>100)P=100;
    printf("POINTS %.12f\n",P);
    return 0;
}
