#include <bits/stdc++.h>
using namespace std;
int main(int argc,char**argv){
    if(argc<4){printf("POINTS 0\n");return 0;}
    ifstream fin(argv[1]); if(!fin){printf("POINTS 0\n");return 0;}
    int T; if(!(fin>>T)){printf("POINTS 0\n");return 0;}
    if(T<0||T>1000){printf("POINTS 0\n");return 0;}
    struct Scen{int N,M; vector<pair<int,int>> E; int K; vector<vector<int>> C;};
    vector<Scen> sc(T);
    for(int s=0;s<T;s++){
        int N,M; if(!(fin>>N>>M)){printf("POINTS 0\n");return 0;}
        sc[s].N=N; sc[s].M=M;
        for(int i=0;i<M;i++){int a,b; if(!(fin>>a>>b)){printf("POINTS 0\n");return 0;} if(a>b) swap(a,b); sc[s].E.push_back({a,b});}
    }
    ifstream fout(argv[2]); if(!fout){printf("POINTS 0\n");return 0;}
    for(int s=0;s<T;s++){
        int K; if(!(fout>>K)){printf("POINTS 0\n");return 0;}
        if(K<1||K>240){printf("POINTS 0\n");return 0;}
        vector<int> Q(K);
        for(int i=0;i<K;i++){ if(!(fout>>Q[i])){printf("POINTS 0\n");return 0;} }
        vector<vector<int>> C(K);
        for(int i=0;i<K;i++){
            if(Q[i]!=K){printf("POINTS 0\n");return 0;}
            C[i].resize(K);
            for(int j=0;j<K;j++){ if(!(fout>>C[i][j])){printf("POINTS 0\n");return 0;} }
        }
        sc[s].K=K; sc[s].C=std::move(C);
    }
    for(int s=0;s<T;s++){
        int N=sc[s].N;
        if(N<1){printf("POINTS 0\n");return 0;}
        int K=sc[s].K;
        auto &C=sc[s].C;
        vector<char> seen(N+1,0);
        for(int i=0;i<K;i++)for(int j=0;j<K;j++){
            int c=C[i][j];
            if(c<1||c>N){printf("POINTS 0\n");return 0;}
            seen[c]=1;
        }
        for(int c=1;c<=N;c++) if(!seen[c]){printf("POINTS 0\n");return 0;}
        // required pairs set encoded
        unordered_set<long long> req;
        req.reserve(sc[s].M*2+10);
        for(auto &e:sc[s].E){
            long long a=e.first,b=e.second;
            if(a<1||b>N||a==b){printf("POINTS 0\n");return 0;}
            req.insert(a*(long long)(N+1)+b);
        }
        // pairs from map
        unordered_set<long long> got;
        got.reserve(K*K*2+10);
        for(int i=0;i<K;i++)for(int j=0;j<K;j++){
            int c=C[i][j];
            if(i+1<K){int d=C[i+1][j]; if(c!=d){int a=min(c,d),b=max(c,d); got.insert(a*(long long)(N+1)+b);} }
            if(j+1<K){int d=C[i][j+1]; if(c!=d){int a=min(c,d),b=max(c,d); got.insert(a*(long long)(N+1)+b);} }
        }
        if(got.size()!=req.size()){printf("POINTS 0\n");return 0;}
        for(auto x:req) if(!got.count(x)){printf("POINTS 0\n");return 0;}
    }
    // Need score for each scenario; environment expects one POINTS per test file.
    // Test files have T=1. If multiple scenarios, use the mean of their per-scenario scores.
    double total=0; int cntsc=0;
    for(int s=0;s<T;s++){
        double N=sc[s].N, K=sc[s].K;
        double L=60.0*max(0.0,(6.0-K/N)/4.5);
        double P;
        if(K==0) P=100;
        else if(L<=60.0) P=max(0.0,L);
        else { double r=1.5*N/K; P=min(100.0,60.0+log(r)); }
        if(!isfinite(P))P=0;
        P=max(0.0,min(100.0,P));
        total+=P; cntsc++;
    }
    double P=cntsc?total/cntsc:0;
    printf("POINTS %.10f\n",P);
    return 0;
}
