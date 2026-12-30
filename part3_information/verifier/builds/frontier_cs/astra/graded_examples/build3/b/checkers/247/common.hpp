#pragma once
#include <bits/stdc++.h>
using namespace std;
struct Invalid {};
inline void require(bool ok) { if (!ok) throw Invalid(); }
// Bounded streaming: no allocation depends on an untrusted token or file size.
class Reader {
    FILE* f=nullptr; char buf[65536]; size_t at=0, len=0, total=0;
    static constexpr size_t LIMIT=128ull*1024*1024;
    int peek() {
        if(at==len) { len=fread(buf,1,sizeof(buf),f); at=0; total+=len;
            require(total<=LIMIT); if(!len) { require(!ferror(f)); return EOF; } }
        return (unsigned char)buf[at];
    }
    static bool space(int c) { return c==' ' || (c>=9 && c<=13); }
public:
    Reader(const char* path) { f=fopen(path,"rb"); require(f!=nullptr); }
    ~Reader() { if(f) fclose(f); }
    Reader(const Reader&)=delete;
    string token(size_t bound=256) {
        int c; while(space(c=peek())) ++at;
        require(c!=EOF); string s;
        while((c=peek())!=EOF && !space(c)) { require(s.size()<bound); s.push_back(c); ++at; }
        return s;
    }
    long long integer() {
        string s=token(); size_t i=0; bool neg=false;
        if(s[i]=='-' || s[i]=='+') { neg=s[i]=='-'; ++i; }
        require(i<s.size()); unsigned long long v=0, lim=neg?(1ull<<63):LLONG_MAX;
        for(;i<s.size();++i) { require(s[i]>='0' && s[i]<='9'); unsigned d=s[i]-'0'; require(v<=(lim-d)/10); v=v*10+d; }
        if(neg) return v==(1ull<<63)?LLONG_MIN:-(long long)v;
        return (long long)v;
    }
    int bounded(long long lo,long long hi) { long long v=integer(); require(v>=lo && v<=hi); return (int)v; }
    double real() { string s=token(); char* end; double x=strtod(s.c_str(),&end); require(end==s.c_str()+s.size() && end!=s.c_str() && isfinite(x)); return x; }
    void eof() { int c; while(space(c=peek())) ++at; require(c==EOF); }
};
inline double maximize(double x,double a) { require(a>0); return x<=a?60*x/a:min(100.0,60+log(x/a)); }
inline double minimize(double x,double a) { require(a>0 && x>=0); return x==0?100:x>=a?60*a/x:min(100.0,60+log(a/x)); }
double check(Reader&,Reader&,Reader&);
int main(int argc,char**argv) {
    double points=0;
    try { require(argc==4); Reader in(argv[1]),out(argv[2]),ref(argv[3]); points=check(in,out,ref); }
    catch(...) { points=0; }
    if(!isfinite(points)) points=0;
    cout<<fixed<<setprecision(12)<<"POINTS "<<clamp(points,0.0,100.0)<<'\n';
}
