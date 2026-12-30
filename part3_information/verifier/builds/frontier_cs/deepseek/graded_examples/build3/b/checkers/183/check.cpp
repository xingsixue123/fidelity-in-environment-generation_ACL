#include <bits/stdc++.h>
using namespace std;
int main(int argc,char**argv){
    if(argc<4){printf("POINTS 0\n");return 0;}
    ios::sync_with_stdio(false); cin.tie(nullptr);
    ifstream fin(argv[1]);
    long long n,m; if(!(fin>>n>>m)){printf("POINTS 0\n");return 0;}
    vector<pair<int,int>> edges; edges.reserve((size_t)m);
    for(long long i=0;i<m;i++){int u,v; if(!(fin>>u>>v)){printf("POINTS 0\n");return 0;} edges.push_back({u,v});}
    ifstream fo(argv[2]);
    vector<int> sel(n+1,0);
    for(long long i=1;i<=n;i++){int v; if(!(fo>>v) || (v!=0&&v!=1)){printf("POINTS 0\n");return 0;} sel[i]=v;}
    string extra; if(fo>>extra){printf("POINTS 0\n");return 0;}
    long long K=0; for(int i=1;i<=n;i++) K+=sel[i];
    for(auto &e:edges){ if(sel[e.first]&&sel[e.second]){printf("POINTS 0\n");return 0;} }
    long long R=1; { ifstream rf(argv[3]); long long r; if(rf>>r && r>0) R=r; }
    double Plow=60.0*(double)K/(double)R;
    double P;
    if(Plow<=60.0) P=Plow;
    else P=min(100.0,60.0+log((double)K/(double)R));
    if(P<0)P=0; if(P>100)P=100;
    printf("POINTS %.10f\n",P);
    return 0;
}
