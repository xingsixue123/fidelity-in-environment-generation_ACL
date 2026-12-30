#include <bits/stdc++.h>
using namespace std;
int main(int argc,char**argv){
    if(argc<3){ printf("POINTS 0\n"); return 0; }
    ifstream in(argv[1]);
    long long N;
    if(!(in>>N) || N<1){ printf("POINTS 0\n"); return 0; }
    vector<int> S(N);
    for(long long i=0;i<N;i++) if(!(in>>S[i])){ printf("POINTS 0\n"); return 0; }
    long long M;
    if(!(in>>M) || M<0){ printf("POINTS 0\n"); return 0; }
    vector<int> X(M),Y(M);
    for(long long i=0;i<M;i++) if(!(in>>X[i]>>Y[i])){ printf("POINTS 0\n"); return 0; }
    ifstream out(argv[2]);
    long long R;
    if(!(out>>R) || R<0 || R>M){ printf("POINTS 0\n"); return 0; }
    vector<long long> U(R),Vv(R);
    for(long long k=0;k<R;k++){
        if(!(out>>U[k]>>Vv[k])){ printf("POINTS 0\n"); return 0; }
        if(U[k]<0||U[k]>=N||Vv[k]<0||Vv[k]>=N){ printf("POINTS 0\n"); return 0; }
    }
    long long claimedV;
    if(!(out>>claimedV)){ printf("POINTS 0\n"); return 0; }
    string extra;
    if(out>>extra){ printf("POINTS 0\n"); return 0; }
    long long cost=0;
    for(long long k=0;k<R;k++){
        int jx=X[k], jy=Y[k];
        if(jx<0||jx>=N||jy<0||jy>=N){ printf("POINTS 0\n"); return 0; }
        if(jx!=jy) swap(S[jx],S[jy]);
        long long u=U[k], v=Vv[k];
        if(u!=v) swap(S[u],S[v]);
        cost += llabs(u-v);
    }
    for(long long i=0;i<N;i++) if(S[i]!=i){ printf("POINTS 0\n"); return 0; }
    __int128 V = (__int128)R * (__int128)cost;
    if((__int128)claimedV != V){ printf("POINTS 0\n"); return 0; }
    if(V==0){ printf("POINTS 100.000000000000\n"); return 0; }
    double B=0,H=0;
    if(argc>=4){
        ifstream rf(argv[3]);
        if(!(rf>>B>>H)){ B=0;H=0; }
    }
    double P;
    double Vd=(double)V;
    if(B<=H){ // fallback: use generic target 1 and baseline 2*V
        B=2.0*Vd; H=1.0;
    }
    double Plow = 60.0 * max(0.0, (B - Vd)/(B - H));
    if(Plow<=60.0){
        P=Plow;
    } else {
        double r=H/Vd;
        P=60.0+log(r);
        if(P>100.0)P=100.0;
    }
    if(P<0)P=0;
    if(P>100)P=100;
    printf("POINTS %.12f\n",P);
    return 0;
}
