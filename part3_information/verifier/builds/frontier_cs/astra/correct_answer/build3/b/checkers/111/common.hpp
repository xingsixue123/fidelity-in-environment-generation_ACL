#pragma once
#include <bits/stdc++.h>
#include <sys/stat.h>
using namespace std;
using ll = long long;
using ld = long double;
struct Invalid : exception {};
inline void need(bool b) { if (!b) throw Invalid(); }
// Bounded streaming parser: malformed or enormous output cannot cause allocations.
class Reader {
    FILE* f;
    static bool space(int c) { return c==' ' || c=='\n' || c=='\r' || c=='\t' || c=='\v' || c=='\f'; }
public:
    explicit Reader(const char* path) {
        struct stat s;
        need(stat(path,&s)==0 && S_ISREG(s.st_mode) && s.st_size<=64LL*1024*1024);
        f=fopen(path,"rb"); need(f!=nullptr);
    }
    ~Reader() { fclose(f); }
    Reader(const Reader&)=delete;
    string token(size_t maxlen=256) {
        string s; int c;
        do { c=getc_unlocked(f); } while(space(c));
        need(c!=EOF);
        do {
            need(s.size()<maxlen); s.push_back(char(c)); c=getc_unlocked(f);
        } while(c!=EOF && !space(c));
        return s;
    }
    ll integer(ll lo=LLONG_MIN, ll hi=LLONG_MAX) {
        string s=token(); size_t i=0; bool neg=false;
        if(s[i]=='+' || s[i]=='-') { neg=s[i]=='-'; ++i; }
        need(i<s.size()); unsigned long long v=0, lim=neg?(1ULL<<63):LLONG_MAX;
        for(;i<s.size();++i) {
            need(s[i]>='0' && s[i]<='9'); unsigned d=s[i]-'0';
            need(v<=(lim-d)/10); v=v*10+d;
        }
        ll x=neg?(v==(1ULL<<63)?LLONG_MIN:-(ll)v):(ll)v;
        need(x>=lo && x<=hi); return x;
    }
    double real() {
        string s=token(); char* e=nullptr;
        double x=strtod(s.c_str(),&e);
        need(e==s.c_str()+s.size() && e!=s.c_str() && isfinite(x)); return x;
    }
    void end() {
        int c; do { c=getc_unlocked(f); } while(space(c)); need(c==EOF && !ferror(f));
    }
};
inline ld upper(ld ratio) { need(ratio>0); return min(100.L,60.L+logl(ratio)); }
inline ld maximize(ld x,ld a) { need(a>0); return x<=a?60*x/a:upper(x/a); }
inline ld minimize(ld x,ld a) { need(a>0); return x==0?100:(x>=a?60*a/x:upper(a/x)); }
ld check(Reader&,Reader&,const char*);
int main(int argc,char** argv) {
    ld p=0;
    try { need(argc==4); Reader in(argv[1]),out(argv[2]); p=check(in,out,argv[3]); }
    catch(...) { p=0; }
    if(!isfinite(p)) p=0;
    cout<<fixed<<setprecision(12)<<"POINTS "<<max(0.L,min(100.L,p))<<'\n';
}
