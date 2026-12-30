// Checker for problem 15 (prefix/suffix swap sorting). Usage: check <in> <out> <ref>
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
    long long n; if(!in.readInt(n)) finish(0,"bad input");
    vector<int> p(n);
    for(auto& v:p){ long long t; if(!in.readInt(t)) finish(0,"bad input"); v=(int)t; }
    fclose(fi);
    FILE* fo=fopen(argv[2],"rb"); if(!fo) finish(0,"cannot open output");
    Reader out(fo);
    long long m;
    if(!out.readInt(m)) finish(0,"cannot read m");
    if(m<0 || m>4*n) finish(0,"m out of range");
    vector<int> tmp(n);
    for(long long i=0;i<m;i++){
        long long x,y;
        if(!out.readInt(x) || !out.readInt(y)) finish(0,"cannot read operation");
        if(x<=0 || y<=0 || x+y>=n) finish(0,"invalid operation");
        // [prefix x | middle | suffix y] -> [suffix | middle | prefix]
        long long mid=n-x-y;
        copy(p.begin()+(n-y), p.end(), tmp.begin());
        copy(p.begin()+x, p.begin()+x+mid, tmp.begin()+y);
        copy(p.begin(), p.begin()+x, tmp.begin()+y+mid);
        p.swap(tmp);
    }
    if(!out.atEof()) finish(0,"extra tokens after the operations");
    for(long long i=0;i<n;i++) if(p[i]!=i+1) finish(0,"final permutation is not sorted");
    double x=(double)m, N=(double)n;
    double P;
    if(m==0) P=100;
    else{
        double a=2*N+1;
        double L=60*max(0.0,(4*N-x)/(2*N-1));
        if(L<=60) P=L; else P=min(100.0, 60+log(a/x));
    }
    finish(P,"ok");
}
