#pragma once
#include <bits/stdc++.h>
#include <sys/stat.h>
using namespace std;
struct Invalid {};
struct GraderError : runtime_error { using runtime_error::runtime_error; };
inline void require(bool b) { if (!b) throw Invalid(); }
inline bool spacechar(int c) { return c==' ' || c=='\t' || c=='\n' || c=='\r' || c=='\v' || c=='\f'; }
// Bounded streaming parser: never allocate in proportion to an untrusted token.
struct Reader {
    FILE *f; unsigned char buf[65536]; size_t at=0, len=0, consumed=0, limit;
    explicit Reader(const char *path, size_t cap=128ull<<20): limit(cap) {
        f=fopen(path,"rb"); require(f);
        struct stat st;
        if (!fstat(fileno(f),&st) && S_ISREG(st.st_mode) && uint64_t(st.st_size)>limit) { fclose(f); f=nullptr; throw Invalid(); }
    }
    ~Reader() { if(f) fclose(f); }
    int peek() {
        if(at==len) { len=fread(buf,1,sizeof(buf),f); at=0; if(!len) { require(!ferror(f)); return EOF; } }
        return buf[at];
    }
    int get() { int c=peek(); if(c!=EOF) { require(++consumed<=limit); ++at; } return c; }
    void ws() { while(spacechar(peek())) get(); }
    bool end() { ws(); return peek()==EOF; }
    long long integer() {
        ws(); bool neg=false; int c=peek();
        if(c=='+' || c=='-') { neg=c=='-'; get(); }
        require(peek()>='0' && peek()<='9');
        uint64_t v=0, bound=uint64_t(LLONG_MAX)+neg;
        while((c=peek())>='0' && c<='9') { unsigned d=get()-'0'; require(v<=(bound-d)/10); v=v*10+d; }
        require(c==EOF || spacechar(c));
        if(neg && v==uint64_t(LLONG_MAX)+1) return LLONG_MIN;
        return neg ? -static_cast<long long>(v) : static_cast<long long>(v);
    }
    int integer(int lo,int hi) { auto v=integer(); require(v>=lo && v<=hi); return int(v); }
    string token(size_t cap=256) {
        ws(); string s;
        while(peek()!=EOF && !spacechar(peek())) { require(s.size()<cap); s+=char(get()); }
        require(!s.empty()); return s;
    }
    long double real() {
        string s=token(); size_t i=0;
        if(s[i]=='+' || s[i]=='-') ++i;
        bool digit=false;
        while(i<s.size() && isdigit((unsigned char)s[i])) {digit=true; ++i;}
        if(i<s.size() && s[i]=='.') { ++i; while(i<s.size() && isdigit((unsigned char)s[i])) {digit=true; ++i;} }
        require(digit);
        if(i<s.size() && (s[i]=='e'||s[i]=='E')) {
            ++i; if(i<s.size() && (s[i]=='+'||s[i]=='-')) ++i;
            size_t start=i; while(i<s.size() && isdigit((unsigned char)s[i])) ++i; require(i>start);
        }
        require(i==s.size()); char *e=nullptr; errno=0;
        long double v=strtold(s.c_str(),&e); require(isfinite(v) && *e==0); return v;
    }
    bool line(string &s,size_t cap) {
        s.clear(); if(peek()==EOF) return false;
        while(peek()!=EOF && peek()!='\n') {require(s.size()<cap); s+=char(get());}
        bool newline=peek()=='\n';
        if(newline) get();
        if(newline && !s.empty() && s.back()=='\r') s.pop_back();
        return true;
    }
};
inline double minimizing(double x,double a,double lower) {
    if(x==0) return 100;
    if(lower<=60) return max(0.0,lower);
    return min(100.0,60+log(a/x));
}
inline double maximizing(double x,double a,double lower) {
    if(lower<=60) return max(0.0,lower);
    return min(100.0,60+log(x/a));
}
template<class F> int run_checker(int argc,char **argv,F check) {
    double score=0;
    try { require(argc==4); score=check(argv); require(isfinite(score)); }
    catch(const GraderError &e) { cerr<<"GRADER ERROR: "<<e.what()<<'\n'; return 2; }
    catch(...) { score=0; }
    cout<<fixed<<setprecision(12)<<"POINTS "<<clamp(score,0.0,100.0)<<'\n'; return 0;
}
struct DSU {
    vector<int> p;
    explicit DSU(int n):p(n,-1){}
    int find(int x) {int r=x; while(p[r]>=0)r=p[r]; while(x!=r){int y=p[x];p[x]=r;x=y;}return r;}
    bool join(int a,int b) {a=find(a);b=find(b);if(a==b)return false;if(p[a]>p[b])swap(a,b);p[a]+=p[b];p[b]=a;return true;}
};
