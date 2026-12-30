#include <bits/stdc++.h>
using namespace std;
struct Scan {
    FILE* f; int c;
    Scan(const char* p){ f=fopen(p,"rb"); c=0; }
    ~Scan(){ if(f) fclose(f); }
    int readch(){ if(c){ int r=c; c=0; return r; } return fgetc(f); }
    bool nextInt(long long &x){
        int ch=readch();
        while(ch!=EOF && (ch==' '||ch=='\n'||ch=='\r'||ch=='\t')) ch=fgetc(f);
        if(ch==EOF) return false;
        bool neg=false; if(ch=='-'){ neg=true; ch=fgetc(f);} if(ch<'0'||ch>'9') return false;
        x=0; int nd=0; while(ch>='0'&&ch<='9'){ if(++nd>18) return false; x=x*10+(ch-'0'); ch=fgetc(f);} if(ch!=EOF)c=ch; if(neg)x=-x; return true;
    }
};
struct DSU{
    vector<int> p, sz;
    DSU(int n):p(n+1),sz(n+1,1){ for(int i=0;i<=n;i++)p[i]=i; }
    int find(int x){ while(p[x]!=x){ p[x]=p[p[x]]; x=p[x]; } return x; }
    bool uni(int a,int b){ a=find(a); b=find(b); if(a==b) return false; if(sz[a]<sz[b])swap(a,b); p[b]=a; sz[a]+=sz[b]; return true; }
};
int main(int argc,char**argv){
    if(argc<4){ puts("POINTS 0"); return 0; }
    Scan in(argv[1]);
    long long N; if(!in.nextInt(N)||N<4||N>100000){ puts("POINTS 0"); return 0; }
    vector<int> deg(N+1,0);
    vector<pair<int,int>> tedges; tedges.reserve(N-1);
    for(int i=2;i<=N;i++){
        long long p; if(!in.nextInt(p)||p<1||p>N){ puts("POINTS 0"); return 0; }
        deg[p]++; deg[i]++;
        tedges.push_back({(int)p,i});
    }
    vector<int> leaves;
    for(int i=1;i<=N;i++) if(deg[i]==1) leaves.push_back(i);
    vector<pair<int,int>> ring;
    int kl=(int)leaves.size();
    if(kl>=2){ for(int i=0;i<kl;i++){ int u=leaves[i], v=leaves[(i+1)%kl]; if(u!=v) ring.push_back({min(u,v),max(u,v)}); } }
    else if(kl==1){ /* self-loop would be meaningless; ignore */ }
    Scan out(argv[2]);
    long long K;
    if(!out.nextInt(K)||K<1||K>4*N){ puts("POINTS 0"); return 0; }
    vector<vector<int>> bags(K);
    vector<vector<int>> colorBags(N+1);
    auto key=[&](int a,int b)->unsigned long long{ if(a>b)swap(a,b); return (unsigned long long)a*((unsigned long long)N+1)+(unsigned long long)b; };
    unordered_set<unsigned long long> pairsSeen;
    pairsSeen.reserve((size_t)K*4+10);
    for(long long i=0;i<K;i++){
        long long sz; if(!out.nextInt(sz)||sz<0||sz>4){ puts("POINTS 0"); return 0; }
        bags[i].resize((size_t)sz);
        for(long long j=0;j<sz;j++){
            long long v; if(!out.nextInt(v)||v<1||v>N){ puts("POINTS 0"); return 0; }
            for(int w: bags[i]) if(w==(int)v){ puts("POINTS 0"); return 0; }
            bags[i][j]=(int)v;
        }
        for(int a=0;a<(int)sz;a++) for(int b=a+1;b<(int)sz;b++) pairsSeen.insert(key(bags[i][a],bags[i][b]));
        for(int v: bags[i]) colorBags[v].push_back((int)i);
    }
    vector<vector<int>> adj(K);
    DSU dsu((int)K);
    for(long long e=0;e<K-1;e++){
        long long a,b; if(!out.nextInt(a)||!out.nextInt(b)){ puts("POINTS 0"); return 0; }
        if(a<1||a>K||b<1||b>K||a==b){ puts("POINTS 0"); return 0; }
        if(!dsu.uni((int)a,(int)b)){ puts("POINTS 0"); return 0; }
        adj[a-1].push_back((int)b-1); adj[b-1].push_back((int)a-1);
    }
    long long extra; if(out.nextInt(extra)){ puts("POINTS 0"); return 0; }
    // connected tree check (K-1 edges acyclic => connected if no isolated? acyclic graph with K-1 edges may be disconnected only if cycle; DSU union all succeeded => forest; need one component)
    { int root=dsu.find(1); for(int i=1;i<=K;i++) if(dsu.find(i)!=root){ puts("POINTS 0"); return 0; } }
    // all original and ring edges covered by a bag
    for(auto &pr: tedges) if(!pairsSeen.count(key(pr.first,pr.second))){ puts("POINTS 0"); return 0; }
    for(auto &pr: ring) if(!pairsSeen.count(key(pr.first,pr.second))){ puts("POINTS 0"); return 0; }
    // S_j connected
    vector<int> mark(K+1,0), vis(K+1,0);
    vector<int> st;
    for(int color=1;color<=N;color++){
        auto &lst=colorBags[color];
        if(lst.empty()){ puts("POINTS 0"); return 0; }
        int tok=color;
        for(int x: lst) mark[x]=tok;
        st.clear(); st.push_back(lst[0]); vis[lst[0]]=tok; int cnt=1;
        while(!st.empty()){
            int u=st.back(); st.pop_back();
            for(int v: adj[u]) if(mark[v]==tok && vis[v]!=tok){ vis[v]=tok; cnt++; st.push_back(v); }
        }
        if(cnt!=(int)lst.size()){ puts("POINTS 0"); return 0; }
    }
    double x=(double)K;
    double a=3.0*N;
    double L=60.0*max(0.0,(5.0*N-x)/(2.0*N));
    double P;
    if(x==0) P=100.0;
    else if(L<=60.0) P=max(0.0,L);
    else { P=60.0+log(a/x); if(P>100.0)P=100.0; }
    if(P<0)P=0; if(P>100)P=100;
    printf("POINTS %.10f\n",P);
    return 0;
}
