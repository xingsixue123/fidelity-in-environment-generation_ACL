#include <bits/stdc++.h>
using namespace std;
int main(int argc,char**argv){
    if(argc<4){printf("POINTS 0\n");return 0;}
    ios::sync_with_stdio(false); cin.tie(nullptr);
    ifstream fin(argv[1]); long long n; if(!(fin>>n) || n<1){printf("POINTS 0\n");return 0;}
    ifstream fo(argv[2]);
    vector<int> f(n+1);
    for(long long i=1;i<=n;i++){
        long long v; if(!(fo>>v)){printf("POINTS 0\n");return 0;}
        if(v!=1 && v!=-1){printf("POINTS 0\n");return 0;}
        f[i]=(int)v;
    }
    string extra; if(fo>>extra){printf("POINTS 0\n");return 0;}
    if(f[1]!=1){printf("POINTS 0\n");return 0;}
    vector<int> spf(n+1);
    for(long long i=0;i<=n;i++) spf[i]=(int)i;
    for(long long i=2;i*i<=n;i++) if(spf[i]==i){
        for(long long j=i*i;j<=n;j+=i) if(spf[j]==j) spf[j]=(int)i;
    }
    for(long long i=2;i<=n;i++){
        if(f[i] != f[spf[i]]*f[i/spf[i]]){printf("POINTS 0\n");return 0;}
    }
    long long s=0,M=0;
    for(long long i=1;i<=n;i++){ s+=f[i]; M=max(M, llabs(s)); }
    long long R=0; { ifstream rf(argv[3]); long long v; if(rf>>v) R=v; }
    if(R<=0) R=1;
    double P;
    double L=60.0*(double)R/(double)M;
    if(L<=60.0) P=L;
    else { double r=(double)R/(double)M; P=min(100.0,60.0+log(r)); }
    if(P<0)P=0; if(P>100)P=100;
    printf("POINTS %.10f\n",P);
    return 0;
}
