// Checker for problem 225 (merging sets). Usage: check <in> <out> <ref>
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
static u64 splitmix(u64 x){ x+=0x9e3779b97f4a7c15ULL; x=(x^(x>>30))*0xbf58476d1ce4e5b9ULL; x=(x^(x>>27))*0x94d049bb133111ebULL; return x^(x>>31); }

int main(int argc, char** argv){
    if(argc<3) finish(0,"usage");
    FILE* fi=fopen(argv[1],"rb"); if(!fi) finish(0,"cannot open input");
    Reader in(fi);
    long long n,q; if(!in.readInt(n) || !in.readInt(q)) finish(0,"bad input");
    vector<int> a(n+1);
    for(int i=1;i<=n;i++){ long long t; if(!in.readInt(t)) finish(0,"bad input"); a[i]=(int)t; }
    vector<int> L(q), R(q);
    for(int i=0;i<q;i++){ long long l,r; if(!in.readInt(l)||!in.readInt(r)) finish(0,"bad input"); L[i]=l; R[i]=r; }
    fclose(fi);
    const u64 SALT=0x5bd1e9955bd1e995ULL ^ (u64)(n*1000003ULL+q);
    vector<u64> pre(n+1,0);
    for(int i=1;i<=n;i++) pre[i]=pre[i-1]+splitmix(SALT+(u64)a[i]);

    FILE* fo=fopen(argv[2],"rb"); if(!fo) finish(0,"cannot open output");
    Reader out(fo);
    long long cnt;
    if(!out.readInt(cnt)) finish(0,"cannot read cnt");
    const long long LIM=2200000;
    if(cnt<n || cnt>LIM) finish(0,"cnt out of range");
    vector<int> mn(cnt+1), mx(cnt+1), sz(cnt+1);
    vector<u64> h(cnt+1);
    for(int i=1;i<=n;i++){ mn[i]=mx[i]=a[i]; sz[i]=1; h[i]=splitmix(SALT+(u64)a[i]); }
    for(long long i=n+1;i<=cnt;i++){
        long long u,v;
        if(!out.readInt(u)||!out.readInt(v)) finish(0,"cannot read merge operation");
        if(u<1||v<1||u>=i||v>=i) finish(0,"merge index out of range");
        if(!(mx[u]<mn[v])) finish(0,"merge precondition g(S_u)<f(S_v) violated");
        mn[i]=mn[u]; mx[i]=mx[v]; sz[i]=sz[u]+sz[v]; h[i]=h[u]+h[v];
    }
    for(int i=0;i<q;i++){
        long long k;
        if(!out.readInt(k)) finish(0,"cannot read requirement answer");
        if(k<1||k>cnt) finish(0,"requirement set id out of range");
        int len=R[i]-L[i]+1;
        u64 H=pre[R[i]]-pre[L[i]-1];
        if(sz[k]!=len || h[k]!=H) finish(0,"required set not produced");
    }
    if(!out.atEof()) finish(0,"extra tokens in output");
    double c=(double)cnt, P;
    double Plow=100*(1-c/2200000.0);
    if(Plow<=60) P=Plow; else P=min(100.0, 60+log(880000.0/c));
    finish(P,"ok");
}
