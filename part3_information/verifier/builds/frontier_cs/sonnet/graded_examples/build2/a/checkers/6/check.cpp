// Checker for problem 6 (IOI 2024 World Map). Usage: check <in> <out> <ref>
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

int main(int argc, char** argv){
    if(argc<3) finish(0,"usage");
    FILE* fi=fopen(argv[1],"rb"); if(!fi) finish(0,"cannot open input");
    Reader in(fi);
    long long T; if(!in.readInt(T) || T<1) finish(0,"bad input");
    struct Sc{ int N; vector<pair<int,int>> e; };
    vector<Sc> sc(T);
    for(auto& s:sc){
        long long N,M; if(!in.readInt(N)||!in.readInt(M)) finish(0,"bad input");
        s.N=N;
        for(long long i=0;i<M;i++){ long long a,b; if(!in.readInt(a)||!in.readInt(b)) finish(0,"bad input"); s.e.push_back({(int)a,(int)b}); }
    }
    fclose(fi);
    FILE* fo=fopen(argv[2],"rb"); if(!fo) finish(0,"cannot open output");
    Reader out(fo);
    double total=0;
    for(long long t=0;t<T;t++){
        int N=sc[t].N;
        long long K; if(!out.readInt(K)) finish(0,"cannot read P");
        if(K<1||K>240) finish(0,"K out of range (1..240)");
        for(long long i=0;i<K;i++){ long long q; if(!out.readInt(q)) finish(0,"cannot read row length"); if(q!=K) finish(0,"row length differs from K (map must be square)"); }
        vector<vector<int>> C(K, vector<int>(K));
        for(int i=0;i<K;i++) for(int j=0;j<K;j++){
            long long c; if(!out.readInt(c)) finish(0,"cannot read cell");
            if(c<1||c>N) finish(0,"color out of range");
            C[i][j]=(int)c;
        }
        vector<vector<char>> adj(N+1, vector<char>(N+1,0)), seen(N+1, vector<char>(N+1,0));
        for(auto& e:sc[t].e){ adj[e.first][e.second]=adj[e.second][e.first]=1; }
        vector<char> used(N+1,0);
        for(int i=0;i<K;i++) for(int j=0;j<K;j++){
            used[C[i][j]]=1;
            int dx[2]={0,1}, dy[2]={1,0};
            for(int d=0;d<2;d++){
                int x=i+dx[d], y=j+dy[d]; if(x>=K||y>=K) continue;
                int a=C[i][j], b=C[x][y];
                if(a!=b){
                    if(!adj[a][b]) finish(0,"adjacent cells have non-adjacent countries");
                    seen[a][b]=seen[b][a]=1;
                }
            }
        }
        for(int c=1;c<=N;c++) if(!used[c]) finish(0,"a color does not appear");
        for(auto& e:sc[t].e) if(!seen[e.first][e.second]) finish(0,"an adjacent pair is not realized on the map");
        double x=(double)K, n=(double)N, P;
        double L=60*max(0.0,(6-x/n)/4.5);
        if(L<=60) P=L; else P=min(100.0, 60+log(1.5*n/x));
        total+=P;
    }
    if(!out.atEof()) finish(0,"extra tokens in output");
    finish(total/T,"ok");
}
