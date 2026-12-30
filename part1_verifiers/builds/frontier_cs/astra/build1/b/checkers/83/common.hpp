#pragma once
#include <bits/stdc++.h>
using namespace std;
struct Invalid {};
inline void need(bool b) { if (!b) throw Invalid(); }
// Bounded streaming parser: malformed or excessively padded output cannot
// consume unbounded memory/CPU. Never read the whole contestant file.
class Reader {
    FILE* f;
    size_t used=0;
    static constexpr size_t LIMIT=64u*1024u*1024u;
    int get() { need(++used<=LIMIT); return getc_unlocked(f); }
public:
    explicit Reader(const char* path):f(fopen(path,"rb")) { need(f!=nullptr); }
    ~Reader(){ if(f) fclose(f); }
    string token(bool optional=false) {
        int c; do { c=get(); } while(c!=EOF && isspace((unsigned char)c));
        if(c==EOF) { need(optional); return {}; }
        string s;
        do { need(s.size()<256); s.push_back(char(c)); c=get(); }
        while(c!=EOF && !isspace((unsigned char)c));
        return s;
    }
    long long integer(long long lo=LLONG_MIN,long long hi=LLONG_MAX) {
        string s=token(); size_t i=0; bool neg=false;
        if(s[0]=='+' || s[0]=='-') { neg=s[0]=='-'; ++i; }
        need(i<s.size()); unsigned long long v=0;
        const auto cap=neg?(1ULL<<63):(unsigned long long)LLONG_MAX;
        for(;i<s.size();++i) {
            need(s[i]>='0'&&s[i]<='9'); unsigned d=s[i]-'0';
            need(v<=(cap-d)/10); v=v*10+d;
        }
        long long x=neg?(v==(1ULL<<63)?LLONG_MIN:-(long long)v):(long long)v;
        need(x>=lo&&x<=hi); return x;
    }
    double real() {
        string s=token(); char* end=nullptr;
        double v=strtod(s.c_str(),&end);
        need(end==s.c_str()+s.size() && end!=s.c_str() && isfinite(v));
        return v;
    }
    void finish(){ need(token(true).empty()); }
};
inline double max_score(double x,double a) {
    need(a>0); return x<=a?60*x/a:min(100.0,60+log(x/a));
}
inline double min_score(double x,double a) {
    need(a>0); if(x==0) return 100;
    return x>=a?60*a/x:min(100.0,60+log(a/x));
}
template<class F> int checked(int argc,F f) {
    double p=0;
    try { need(argc==4); p=f(); if(!isfinite(p))p=0; }
    catch(...) { p=0; }
    cout<<fixed<<setprecision(12)<<"POINTS "<<clamp(p,0.0,100.0)<<'\n';
    return 0;
}
