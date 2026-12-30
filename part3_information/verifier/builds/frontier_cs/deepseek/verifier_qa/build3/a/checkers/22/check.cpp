#include <bits/stdc++.h>
using namespace std;
struct Scanner {
    string data; size_t pos=0; bool ok=true;
    static Scanner fromFile(const string& path, size_t cap){
        Scanner s; ifstream f(path, ios::binary);
        if(!f){ s.ok=false; return s; }
        f.seekg(0,ios::end); size_t sz=(size_t)f.tellg(); f.seekg(0,ios::beg);
        if(sz>cap){ s.ok=false; return s; }
        s.data.resize(sz); f.read(&s.data[0],sz);
        if(!f && sz) s.ok=false; return s;
    }
    bool hasNext(){ while(pos<data.size() && isspace((unsigned char)data[pos])) pos++; return pos<data.size(); }
    bool nextInt(long long &v){
        if(!hasNext()) return false;
        bool neg=false;
        if(data[pos]=='+'||data[pos]=='-'){ neg=(data[pos]=='-'); pos++; }
        if(pos>=data.size() || !isdigit((unsigned char)data[pos])){ ok=false; return false; }
        long long x=0;
        while(pos<data.size() && isdigit((unsigned char)data[pos])){
            if(x>(LLONG_MAX-9)/10){ ok=false; return false; }
            x=x*10+(data[pos]-'0'); pos++;
        }
        v=neg?-x:x; return true;
    }
};
struct DSU{
    vector<int> p, r;
    DSU(int n=0){init(n);}
    void init(int n){p.resize(n);r.assign(n,0);iota(p.begin(),p.end(),0);}
    int find(int x){while(p[x]!=x){p[x]=p[p[x]];x=p[x];}return x;}
    bool unite(int a,int b){a=find(a);b=find(b);if(a==b)return false;if(r[a]<r[b])swap(a,b);p[b]=a;if(r[a]==r[b])r[a]++;return true;}
};
static double clampP(double v){if(!isfinite(v))return 0;return max(0.0,min(100.0,v));}
int main(int argc,char**argv){
    if(argc<4){printf("POINTS 0\n");return 0;}
    Scanner in=Scanner::fromFile(argv[1],64ull<<20);
    Scanner out=Scanner::fromFile(argv[2],32ull<<20);
    if(!in.ok||!out.ok){printf("POINTS 0\n");return 0;}
    long long N; if(!in.nextInt(N)||N<1||N>100000){printf("POINTS 0\n");return 0;}
    vector<int> par(N+1,0);
    for(long long i=2;i<=N;i++){
        long long p; if(!in.nextInt(p)||p<1||p>i-1){printf("POINTS 0\n");return 0;}
        par[i]=(int)p;
    }
    // original tree edges and leaves (degree)
    vector<int> deg(N+1,0);
    vector<pair<int,int>> orig;
    orig.reserve(N-1);
    for(int i=2;i<=N;i++){ orig.push_back({(int)par[i],i}); deg[par[i]]++; deg[i]++; }
    vector<int> leaves;
    for(int i=1;i<=N;i++) if(deg[i]==1) leaves.push_back(i);
    sort(leaves.begin(),leaves.end());
    vector<pair<int,int>> roads=orig;
    if(leaves.size()>=2){
        for(size_t i=0;i<leaves.size();i++){
            int u=leaves[i], v=leaves[(i+1)%leaves.size()];
            if(u>v) swap(u,v);
            roads.push_back({u,v});
        }
    }
    long long K; if(!out.nextInt(K)||K<1||K>4*N){printf("POINTS 0\n");return 0;}
    const long long SZCAP=1000;
    vector<vector<int>> bags(K+1);
    bool valid=true;
    vector<int> mark(N+1,0); int stamp=0;
    for(long long i=1;i<=K && valid;i++){
        long long s; if(!out.nextInt(s)){valid=false;break;}
        if(s<0||s>SZCAP){valid=false;break;}
        stamp++;
        for(long long t=0;t<s;t++){
            long long v; if(!out.nextInt(v)){valid=false;break;}
            if(v<1||v>N){valid=false;break;}
            if(mark[(int)v]!=stamp){ mark[(int)v]=stamp; bags[i].push_back((int)v); }
        }
        if(!valid)break;
        if(bags[i].size()>4){valid=false;break;}
    }
    vector<pair<int,int>> edges;
    if(valid){
        edges.reserve(K>0?K-1:0);
        for(long long i=0;i<K-1;i++){
            long long a,b; if(!out.nextInt(a)||!out.nextInt(b)){valid=false;break;}
            if(a<1||a>K||b<1||b>K||a==b){valid=false;break;}
            edges.push_back({(int)a,(int)b});
        }
    }
    if(valid && out.hasNext()) valid=false;
    if(!valid){printf("POINTS 0\n");return 0;}
    // new graph must be a tree
    {
        DSU d((int)K+1);
        bool cycle=false;
        for(auto &e:edges) if(!d.unite(e.first,e.second)){ cycle=true; break; }
        if(cycle) valid=false;
        if(valid){
            int root=d.find(1);
            for(int i=2;i<=K;i++) if(d.find(i)!=root){valid=false;break;}
        }
    }
    if(!valid){printf("POINTS 0\n");return 0;}
    // every original vertex appears in some bag
    {
        vector<char> seen(N+1,0);
        for(int i=1;i<=K;i++) for(int v:bags[i]) seen[v]=1;
        for(int v=1;v<=N;v++) if(!seen[v]){valid=false;break;}
    }
    if(!valid){printf("POINTS 0\n");return 0;}
    // required roads covered by some bag
    {
        vector<unsigned long long> covered;
        covered.reserve((size_t)K*6+16);
        for(int i=1;i<=K;i++){
            auto &b=bags[i];
            for(size_t x=0;x<b.size();x++) for(size_t y=x+1;y<b.size();y++){
                int u=b[x], v=b[y]; if(u>v)swap(u,v);
                covered.push_back(((unsigned long long)u<<32)|(unsigned)v);
            }
        }
        sort(covered.begin(),covered.end());
        covered.erase(unique(covered.begin(),covered.end()),covered.end());
        for(auto &e:roads){
            int u=e.first,v=e.second; if(u>v)swap(u,v);
            unsigned long long key=((unsigned long long)u<<32)|(unsigned)v;
            if(!binary_search(covered.begin(),covered.end(),key)){valid=false;break;}
        }
    }
    if(!valid){printf("POINTS 0\n");return 0;}
    // For each vertex j, S_j non-empty and connected (internal edge count == |S_j|-1)
    vector<int> ssize(N+1,0);
    for(int i=1;i<=K;i++) for(int v:bags[i]) ssize[v]++;
    vector<int> internal(N+1,0);
    for(auto &e:edges){
        auto &A=bags[e.first]; auto &B=bags[e.second];
        if(A.size()>B.size()){ /* iterate smaller, but need intersection anyway */ }
        for(int v:A){
            // check membership in B (size <=4)
            for(int w:B){ if(w==v){ internal[v]++; break; } }
        }
    }
    for(int v=1;v<=N;v++){
        if(ssize[v]<=0){valid=false;break;}
        if(internal[v]!=ssize[v]-1){valid=false;break;}
    }
    if(!valid){printf("POINTS 0\n");return 0;}
    double x=(double)K, a=3.0*(double)N;
    double L=60.0*max(0.0,(5.0*N-x)/(2.0*N));
    double P;
    if(L<=60.0) P=max(0.0,L);
    else P=min(100.0,60.0+log(a/x));
    P=clampP(P);
    printf("POINTS %.10f\n",P);
    return 0;
}
