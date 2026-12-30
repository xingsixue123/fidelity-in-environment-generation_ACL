#pragma once
#include <bits/stdc++.h>
#include <sys/stat.h>
using namespace std;
struct Invalid {};
inline void require(bool ok) { if (!ok) throw Invalid{}; }

// Bounded streaming input: no allocation or scanning proportional to an
// untrusted token length, and no unbounded trailing-whitespace scan.
struct Reader {
    FILE* f = nullptr;
    char buf[65536];
    size_t at=0, len=0, consumed=0;
    static constexpr size_t LIMIT = 128u<<20;
    explicit Reader(const char* path) {
        f=fopen(path,"rb"); require(f);
        struct stat st{};
        if (fstat(fileno(f), &st)==0 && S_ISREG(st.st_mode) && st.st_size>(long long)LIMIT) {
            fclose(f); f=nullptr; throw Invalid{};
        }
    }
    ~Reader() { if(f) fclose(f); }
    int peek() {
        if(at==len) { len=fread(buf,1,sizeof(buf),f); at=0; if(!len) return EOF; }
        return (unsigned char)buf[at];
    }
    int get() { int c=peek(); if(c!=EOF) { ++at; require(++consumed<=LIMIT); } return c; }
    static bool ws(int c) { return c==' ' || c=='\t' || c=='\n' || c=='\r' || c=='\f' || c=='\v'; }
    void space() { while(ws(peek())) get(); }
    string token(size_t maxlen=256) {
        space(); require(peek()!=EOF); string s;
        while(peek()!=EOF && !ws(peek())) { require(s.size()<maxlen); s.push_back(get()); }
        return s;
    }
    long long integer(long long lo=LLONG_MIN, long long hi=LLONG_MAX) {
        space(); int c=peek(); bool neg=false;
        if(c=='+' || c=='-') { neg=c=='-'; get(); }
        require(peek()>='0' && peek()<='9');
        unsigned long long x=0, cap=neg ? (1ull<<63) : (unsigned long long)LLONG_MAX;
        int digits=0;
        while(peek()>='0' && peek()<='9') {
            require(++digits<=64); unsigned d=get()-'0';
            require(x<=(cap-d)/10); x=x*10+d;
        }
        require(peek()==EOF || ws(peek()));
        long long v=neg ? (x==(1ull<<63) ? LLONG_MIN : -(long long)x) : (long long)x;
        require(lo<=v && v<=hi); return v;
    }
    double real() {
        string s=token(); char* end=nullptr;
        double v=strtod(s.c_str(),&end);
        require(end==s.c_str()+s.size() && end!=s.c_str() && isfinite(v)); return v;
    }
    void end() { space(); require(peek()==EOF); }
};
inline double maximize(double x, double a) {
    require(a>0 && isfinite(a));
    return x<=a ? 60*(x/a) : min(100.0,60+log(x/a));
}
inline double minimize(double x, double a) {
    require(a>0 && isfinite(a));
    if(x==0) return 100;
    return x>=a ? 60*(a/x) : min(100.0,60+log(a/x));
}
double solve(Reader&,Reader&,Reader&);
int main(int argc,char** argv) {
    double points=0;
    try {
        require(argc==4); Reader input(argv[1]), output(argv[2]), reference(argv[3]);
        points=solve(input,output,reference);
        if(!isfinite(points)) points=0;
    } catch(...) { points=0; }
    cout<<fixed<<setprecision(12)<<"POINTS "<<clamp(points,0.0,100.0)<<'\n';
    return 0;
}
