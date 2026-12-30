// Checker for problem 22 (tree decomposition of tree + outer ring, bags <= 4). Usage: check <in> <out> <ref>
#include <bits/stdc++.h>
using namespace std;
// ---- tiny buffered token reader (no dependency, robust to garbage) ----
struct Reader {
    FILE* f; unsigned char buf[1<<16]; size_t pos=0, len=0; bool eof=false;
    explicit Reader(FILE* ff):f(ff){}
    int get(){ if(pos==len){ if(eof) return -1; len=fread(buf,1,sizeof buf,f); pos=0; if(len==0){eof=true;return -1;} } return buf[pos++]; }
    int peek(){ int c=get(); if(c>=0) pos--; return c; }
    // reads next whitespace separated token (max maxlen chars). returns false at EOF or if too long.
    bool token(std::string& s, size_t maxlen=64){
        s.clear(); int c;
        while((c=get())>=0 && (c==' '||c=='\n'||c=='\r'||c=='\t'||c=='\v'||c=='\f')) {}
        if(c<0) return false;
        bool ok=true;
        while(c>=0 && !(c==' '||c=='\n'||c=='\r'||c=='\t'||c=='\v'||c=='\f')){ if(s.size()<maxlen) s.push_back((char)c); else ok=false; c=get(); }
        return ok;
    }
    // strict integer: optional sign, digits only. false on EOF/garbage/overflow of long long
    bool readInt(long long& v){
        std::string s; if(!token(s,24)) return false;
        size_t i=0; bool neg=false; if(s[0]=='-'||s[0]=='+'){neg=s[0]=='-'; i=1;}
        if(i>=s.size()) return false;
        unsigned long long x=0;
        for(;i<s.size();i++){ if(s[i]<'0'||s[i]>'9') return false; if(x>(unsigned long long)1e18) return false; x=x*10+(s[i]-'0'); }
        if(x>(unsigned long long)4e18) return false;
        v=neg?-(long long)x:(long long)x; return true;
    }
    bool atEof(){ int c; while((c=peek())>=0 && (c==' '||c=='\n'||c=='\r'||c=='\t'||c=='\v'||c=='\f')) get(); return c<0; }
};

static void finish(double p, const char* msg){
    if(p<0) p=0; if(p>100) p=100;
    if(msg && *msg) printf("%s\n", msg);
    printf("POINTS %.9f\n", p);
    exit(0);
}
typedef unsigned long long u64;

int main(int argc, char** argv){
    if(argc<3) finish(0,"usage");
    FILE* fi=fopen(argv[1],"rb"); if(!fi) finish(0,"cannot open input");
    Reader in(fi);
    long long N; if(!in.readInt(N) || N<2) finish(0,"bad input");
    vector<pair<int,int>> edges; vector<int> deg(N+1,0);
    for(int i=1;i<N;i++){ long long p; if(!in.readInt(p)) finish(0,"bad input"); edges.push_back({(int)p,i+1}); deg[p]++; deg[i+1]++; }
    fclose(fi);
    vector<int> leaves; for(int v=1;v<=N;v++) if(deg[v]==1) leaves.push_back(v);
    int k=leaves.size();
    if(k>=2) for(int i=0;i<k;i++){ int a=leaves[i], b=leaves[(i+1)%k]; if(a!=b) edges.push_back({a,b}); }

    FILE* fo=fopen(argv[2],"rb"); if(!fo) finish(0,"cannot open output");
    Reader out(fo);
    long long K;
    if(!out.readInt(K)) finish(0,"cannot read K");
    if(K<1 || K>4*N) finish(0,"K out of range");
    vector<array<int,4>> bag(K+1); vector<int> bs(K+1,0);
    vector<int> cntS(N+1,0);
    vector<u64> pairs; pairs.reserve(K*3);
    for(long long i=1;i<=K;i++){
        long long s; if(!out.readInt(s)) finish(0,"cannot read bag size");
        if(s<0||s>4) finish(0,"bag size out of range");
        bs[i]=s;
        for(int j=0;j<s;j++){
            long long x; if(!out.readInt(x)) finish(0,"cannot read bag element");
            if(x<1||x>N) finish(0,"bag element out of range");
            for(int t=0;t<j;t++) if(bag[i][t]==x) finish(0,"duplicate element in a bag");
            bag[i][j]=(int)x; cntS[x]++;
        }
        for(int a=0;a<s;a++) for(int b=a+1;b<s;b++){
            u64 x=bag[i][a], y=bag[i][b]; if(x>y) swap(x,y); pairs.push_back(x*(u64)(N+1)+y);
        }
    }
    for(int v=1;v<=N;v++) if(cntS[v]==0) finish(0,"a vertex appears in no bag");
    // tree structure
    vector<int> dsu(K+1); iota(dsu.begin(),dsu.end(),0);
    function<int(int)> fnd=[&](int x){ while(dsu[x]!=x){ dsu[x]=dsu[dsu[x]]; x=dsu[x]; } return x; };
    vector<long long> ec(N+1,0);
    for(long long i=0;i<K-1;i++){
        long long a,b; if(!out.readInt(a)||!out.readInt(b)) finish(0,"cannot read tree edge");
        if(a<1||a>K||b<1||b>K||a==b) finish(0,"tree edge endpoints invalid");
        int ra=fnd(a), rb=fnd(b);
        if(ra==rb) finish(0,"bag graph has a cycle");
        dsu[ra]=rb;
        for(int x=0;x<bs[a];x++) for(int y=0;y<bs[b];y++) if(bag[a][x]==bag[b][y]) ec[bag[a][x]]++;
    }
    if(!out.atEof()) finish(0,"extra tokens in output");
    for(int v=1;v<=N;v++) if(ec[v]!=cntS[v]-1) finish(0,"occurrence set of a vertex is not connected");
    sort(pairs.begin(),pairs.end());
    for(auto& e:edges){
        u64 x=e.first,y=e.second; if(x>y) swap(x,y);
        if(!binary_search(pairs.begin(),pairs.end(),x*(u64)(N+1)+y)) finish(0,"a road is not covered by any bag");
    }
    double X=(double)K, n=(double)N, P;
    double Lx=60*max(0.0,(5*n-X)/(2*n));
    if(Lx<=60) P=Lx; else P=min(100.0, 60+log(3*n/X));
    finish(P,"ok");
}
