#include <bits/stdc++.h>
using namespace std;

struct DSU {
    vector<int> p, r;
    DSU(int n=0){ init(n); }
    void init(int n){ p.resize(n+1); r.assign(n+1,0); iota(p.begin(),p.end(),0); }
    int find(int x){ while(p[x]!=x){ p[x]=p[p[x]]; x=p[x]; } return x; }
    bool unite(int a,int b){ a=find(a); b=find(b); if(a==b) return false; if(r[a]<r[b]) swap(a,b); p[b]=a; if(r[a]==r[b]) r[a]++; return true; }
};

int main(int argc,char**argv){
    if(argc<3){ printf("POINTS 0\n"); return 0; }
    ifstream fin(argv[1]); ifstream fout(argv[2]);
    if(!fin){ printf("POINTS 0\n"); return 0; }
    long long N;
    if(!(fin>>N) || N<1){ printf("POINTS 0\n"); return 0; }
    vector<vector<int>> adj(N+1);
    vector<int> deg(N+1,0);
    for(int i=2;i<=N;i++){
        long long p; if(!(fin>>p)){ printf("POINTS 0\n"); return 0; }
        if(p<1 || p>i-1){ printf("POINTS 0\n"); return 0; }
        adj[(int)p].push_back(i); adj[i].push_back((int)p);
        deg[(int)p]++; deg[i]++;
    }
    vector<int> leaves;
    for(int i=1;i<=N;i++) if(deg[i]==1) leaves.push_back(i);
    // required edges (tree + outer ring), as pairs
    vector<pair<int,int>> req;
    for(int i=1;i<=N;i++) for(int j: adj[i]) if(i<j) req.push_back({i,j});
    int k=leaves.size();
    for(int i=0;i<k;i++){
        int u=leaves[i], v=leaves[(i+1)%k];
        req.push_back({u,v});
    }

    long long K;
    if(!(fout>>K) || K<1 || K>4*N){ printf("POINTS 0\n"); return 0; }

    vector<vector<int>> X(K+1);
    vector<vector<int>> occ(N+1);
    for(long long i=1;i<=K;i++){
        long long s; if(!(fout>>s) || s<0 || s>4){ printf("POINTS 0\n"); return 0; }
        X[i].resize(s);
        vector<int> tmp;
        tmp.reserve(s);
        for(long long t=0;t<s;t++){
            long long v; if(!(fout>>v)){ printf("POINTS 0\n"); return 0; }
            if(v<1||v>N){ printf("POINTS 0\n"); return 0; }
            tmp.push_back((int)v);
        }
        sort(tmp.begin(),tmp.end());
        for(int t=1;t<(int)tmp.size();t++) if(tmp[t]==tmp[t-1]){ printf("POINTS 0\n"); return 0; }
        X[i]=tmp;
        for(int v: tmp) occ[v].push_back((int)i);
    }
    // new tree edges
    vector<vector<int>> tadj(K+1);
    DSU dsu((int)K);
    long long unions=0;
    for(long long e=0;e<K-1;e++){
        long long a,b; if(!(fout>>a>>b)){ printf("POINTS 0\n"); return 0; }
        if(a<1||a>K||b<1||b>K||a==b){ printf("POINTS 0\n"); return 0; }
        if(dsu.unite((int)a,(int)b)) unions++;
        tadj[(int)a].push_back((int)b); tadj[(int)b].push_back((int)a);
    }
    if(unions != K-1){ printf("POINTS 0\n"); return 0; }

    // coverage of all required roads
    {
        unordered_set<unsigned long long> cov;
        cov.reserve((size_t)K*6+10);
        for(long long i=1;i<=K;i++){
            const auto &v=X[i];
            int sz=v.size();
            for(int a=0;a<sz;a++) for(int b=a+1;b<sz;b++){
                unsigned long long key=((unsigned long long)v[a]<<32)|(unsigned)v[b];
                cov.insert(key);
            }
        }
        for(auto &e: req){
            int u=e.first,v=e.second; if(u>v) swap(u,v);
            unsigned long long key=((unsigned long long)u<<32)|(unsigned)v;
            if(!cov.count(key)){ printf("POINTS 0\n"); return 0; }
        }
    }

    // Sj connectivity (induced subgraph must be connected)
    {
        // Use two mark arrays: inS token and visited token
        vector<int> q;
        vector<int> inS(K+1,-1), vis(K+1,-1);
        int token=0;
        for(int j=1;j<=N;j++){
            auto &S=occ[j];
            token++;
            for(int v: S) inS[v]=token;
            q.clear(); q.push_back(S[0]); vis[S[0]]=token; long long cnt=1;
            int head=0;
            while(head<(int)q.size()){
                int u=q[head++];
                for(int w: tadj[u]){
                    if(inS[w]==token && vis[w]!=token){ vis[w]=token; q.push_back(w); cnt++; }
                }
            }
            if(cnt != (long long)S.size()){ printf("POINTS 0\n"); return 0; }
        }
    }

    double x=(double)K, a=3.0*(double)N;
    double L=60.0*max(0.0,(5.0*N - x)/(2.0*N));
    double P;
    if(x==0) P=100.0;
    else if(L<=60.0) P=L;
    else P=min(100.0, 60.0 + log(a/x));
    if(P<0) P=0;
        if(P>100) P=100;
    printf("POINTS %.10f\n", P);
    return 0;
}
