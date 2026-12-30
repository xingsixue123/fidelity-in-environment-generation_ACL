#include <bits/stdc++.h>
using namespace std;
int main(int argc,char**argv){
    if(argc<3){ printf("POINTS 0\n"); return 0; }
    ifstream in(argv[1]);
    long long N,M;
    if(!(in>>N>>M) || N<0 || M<0){ printf("POINTS 0\n"); return 0; }
    vector<pair<int,int>> edges; edges.reserve((size_t)M);
    for(long long i=0;i<M;i++){
        int u,v; if(!(in>>u>>v)){ printf("POINTS 0\n"); return 0; }
        if(u<1||u>N||v<1||v>N) { /* still store */ }
        edges.push_back({u-1,v-1});
    }
    ifstream out(argv[2]);
    vector<int> sel(N,0);
    for(long long i=0;i<N;i++){
        int x; if(!(out>>x)){ printf("POINTS 0\n"); return 0; }
        if(x!=0 && x!=1){ printf("POINTS 0\n"); return 0; }
        sel[i]=x;
    }
    string extra;
    if(out>>extra){ printf("POINTS 0\n"); return 0; }
    for(auto &e: edges){
        int u=e.first,v=e.second;
        if(u>=0&&u<N&&v>=0&&v<N && sel[u] && sel[v]){ printf("POINTS 0\n"); return 0; }
    }
    long long K=0; for(int x:sel) K+=x;
    double R=0;
    if(argc>=4){
        ifstream rf(argv[3]);
        if(rf>>R){ } else R=0;
    }
    if(!(R>0)){
        // fallback: use K as reference if absent (should not happen)
        R=(K>0? (double)K : 1.0);
    }
    double P;
    if((double)K <= R){
        P = 60.0*(double)K/R;
        if(P<0)P=0;
    } else {
        double r=(double)K/R;
        P = 60.0 + log(r);
        if(P>100.0)P=100.0;
    }
    if(P<0)P=0;
    if(P>100)P=100;
    printf("POINTS %.12f\n",P);
    return 0;
}
