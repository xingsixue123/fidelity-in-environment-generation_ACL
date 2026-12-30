#pragma once
#include <bits/stdc++.h>
#include <sys/stat.h>
using namespace std;
struct Invalid {};
inline void need(bool b) { if (!b) throw Invalid{}; }
inline string read_file(const char* path, size_t limit) {
    struct stat s;
    need(stat(path, &s)==0 && S_ISREG(s.st_mode) && s.st_size>=0 && (uint64_t)s.st_size<=limit);
    ifstream f(path, ios::binary); need(bool(f));
    string data((size_t)s.st_size, '\0');
    if (!data.empty()) { f.read(data.data(), data.size()); need((size_t)f.gcount()==data.size()); }
    return data;
}
struct Tokens {
    string data; size_t p=0;
    Tokens(const char* path, size_t cap): data(read_file(path,cap)) {}
    static bool ws(unsigned char c) { return c==' ' || (c>=9 && c<=13); }
    void skip() { while(p<data.size() && ws(data[p])) ++p; }
    string_view token() {
        skip(); size_t b=p; while(p<data.size() && !ws(data[p])) ++p;
        need(p>b && p-b<=128); return string_view(data).substr(b,p-b);
    }
    long long integer(long long lo, long long hi) {
        auto t=token(); size_t i=0; bool neg=false;
        if(t[i]=='+' || t[i]=='-') {neg=t[i]=='-'; ++i;}
        need(i<t.size()); uint64_t v=0;
        for(;i<t.size();++i) { need(t[i]>='0' && t[i]<='9'); unsigned d=t[i]-'0'; need(v<=(uint64_t(LLONG_MAX)-d)/10); v=v*10+d; }
        long long x=neg?-(long long)v:(long long)v; need(x>=lo && x<=hi); return x;
    }
    long double real() {
        auto t=token(); size_t i=0;
        if(t[i]=='+' || t[i]=='-') ++i;
        bool digit=false;
        while(i<t.size() && isdigit((unsigned char)t[i])) {digit=true; ++i;}
        if(i<t.size() && t[i]=='.') {++i; while(i<t.size() && isdigit((unsigned char)t[i])) {digit=true; ++i;}}
        need(digit);
        if(i<t.size() && (t[i]=='e'||t[i]=='E')) {
            ++i; if(i<t.size() && (t[i]=='+'||t[i]=='-')) ++i;
            size_t b=i; while(i<t.size() && isdigit((unsigned char)t[i])) ++i; need(i>b);
        }
        need(i==t.size()); string s(t); char* end=nullptr; errno=0;
        long double x=strtold(s.c_str(),&end); need(end==s.c_str()+s.size() && isfinite(x) && errno!=ERANGE); return x;
    }
    void finish() {skip(); need(p==data.size());}
};
inline vector<string> lines(const string& s) {
    vector<string> v; size_t b=0;
    while(b<s.size()) {size_t e=s.find('\n',b); if(e==string::npos)e=s.size(); string t=s.substr(b,e-b); if(!t.empty()&&t.back()=='\r')t.pop_back(); v.push_back(move(t)); b=e+1;}
    return v;
}
inline long double minimize_score(long double x,long double a,long double low) {
    if(x==0) return 100;
    if(low<=60) return max(0.L,low);
    return min(100.L,60+logl(a/x));
}
inline long double maximize_score(long double x,long double a,long double low) {
    if(low<=60) return max(0.L,low);
    return min(100.L,60+logl(x/a));
}
template<class F> int run_checker(int argc,char** argv,F solve) {
    long double score=0;
    try {need(argc==4); score=solve(argv); if(!isfinite(score))score=0;} catch(...) {score=0;}
    cout<<fixed<<setprecision(12)<<"POINTS "<<max(0.L,min(100.L,score))<<'\n'; return 0;
}
