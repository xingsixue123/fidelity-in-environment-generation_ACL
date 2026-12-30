#include <bits/stdc++.h>
using namespace std;
int main(int argc,char**argv){
    if(argc<4){printf("POINTS 0\n");return 0;}
    ios::sync_with_stdio(false); cin.tie(nullptr);
    ifstream fin(argv[1]); long long n; if(!(fin>>n) || n<1){printf("POINTS 0\n");return 0;}
    vector<int> S(n);
    for(long long i=0;i<n;i++) if(!(fin>>S[i])){printf("POINTS 0\n");return 0;}
    long long M; if(!(fin>>M)){printf("POINTS 0\n");return 0;}
    vector<pair<int,int>> J(M);
    for(long long i=0;i<M;i++) if(!(fin>>J[i].first>>J[i].second)){printf("POINTS 0\n");return 0;}
    ifstream fo(argv[2]);
    long long R; if(!(fo>>R) || R<0 || R>M){printf("POINTS 0\n");return 0;}
    vector<pair<long long,long long>> sw(R);
    for(long long k=0;k<R;k++){ if(!(fo>>sw[k].first>>sw[k].second)){printf("POINTS 0\n");return 0;} }
    long long Vdecl; if(!(fo>>Vdecl)){printf("POINTS 0\n");return 0;}
    string extra; if(fo>>extra){printf("POINTS 0\n");return 0;}
    for(long long k=0;k<R;k++){
        long long u=sw[k].first,v=sw[k].second;
        if(u<0||v<0||u>=n||v>=n){printf("POINTS 0\n");return 0;}
    }
    vector<int> A=S;
    long long cost=0;
    for(long long k=0;k<R;k++){
        int x=J[k].first, y=J[k].second;
        if(x<0||y<0||x>=n||y>=n){printf("POINTS 0\n");return 0;}
        swap(A[x],A[y]);
        long long u=sw[k].first,v=sw[k].second;
        cost += llabs(u-v);
        swap(A[u],A[v]);
    }
    bool sorted=true;
    for(long long i=0;i<n;i++) if(A[i]!=i){sorted=false;break;}
    if(!sorted){printf("POINTS 0\n");return 0;}
    long long V=R*cost;
    if(V!=Vdecl){printf("POINTS 0\n");return 0;}
    double P;
    if(V==0){
        P=100.0;
    } else {
        long double B=0,H=0;
        { ifstream rf(argv[3]); long double b,h; if(rf>>b>>h){B=b;H=h;} }
        if(B<=0){ // no usable reference
            printf("POINTS 0\n"); return 0;
        }
        long double pLow=60.0L*max((long double)0.0,(B-(long double)V)/(B-H));
        if(pLow<=60.0L) P=(double)max((long double)0.0,pLow);
        else {
            long double r=(long double)H/(long double)V;
            if(H<=0){ P=0; }
            else P=(double)min((long double)100.0,60.0L+logl(r));
        }
    }
    if(P<0)P=0; if(P>100)P=100;
    printf("POINTS %.10f\n",P);
    return 0;
}
