#ifndef SCORING_CHECKER_COMMON_H
#define SCORING_CHECKER_COMMON_H
#include <bits/stdc++.h>
using namespace std;
struct Invalid {};
inline void require(bool b) { if (!b) throw Invalid(); }
inline bool spacechar(unsigned char c) { return c==' ' || (c>=9 && c<=13); }
inline string read_file(const char* path, size_t cap, bool truncate=false) {
    ifstream f(path, ios::binary); require(bool(f));
    f.seekg(0,ios::end); auto n=f.tellg(); require(n>=0);
    require(truncate || uint64_t(n)<=cap);
    size_t size=min<uint64_t>(uint64_t(n),cap);
    string s(size,'\0'); f.seekg(0); f.read(s.data(),size); require(size_t(f.gcount())==size);
    return s;
}
struct Tokens {
    string data; size_t p=0;
    Tokens(const char* path,size_t cap=64u<<20):data(read_file(path,cap)){}
    explicit Tokens(string s):data(move(s)){}
    string_view next(size_t cap=128) {
        while(p<data.size() && spacechar(data[p])) ++p;
        size_t st=p;
        while(p<data.size() && !spacechar(data[p])) { ++p; require(p-st<=cap); }
        require(p>st); return string_view(data).substr(st,p-st);
    }
    long long integer(long long lo, long long hi) {
        auto t=next(32); size_t j=0; bool neg=false;
        if(t[j]=='+'||t[j]=='-') {neg=t[j]=='-'; ++j;}
        require(j<t.size()); uint64_t v=0;
        for(;j<t.size();++j) { require(t[j]>='0'&&t[j]<='9'); unsigned d=t[j]-'0';
            require(v<=(uint64_t(LLONG_MAX)-d)/10); v=v*10+d; }
        long long x=neg?-static_cast<long long>(v):static_cast<long long>(v);
        require(x>=lo&&x<=hi); return x;
    }
    long double real() {
        auto t=next(); size_t i=0;
        if(t[i]=='+'||t[i]=='-') ++i;
        bool digit=false;
        while(i<t.size()&&isdigit((unsigned char)t[i])) {digit=true;++i;}
        if(i<t.size()&&t[i]=='.') {++i;while(i<t.size()&&isdigit((unsigned char)t[i])){digit=true;++i;}}
        require(digit);
        if(i<t.size()&&(t[i]=='e'||t[i]=='E')) {
            ++i;if(i<t.size()&&(t[i]=='+'||t[i]=='-'))++i;
            size_t st=i;while(i<t.size()&&isdigit((unsigned char)t[i]))++i;require(i>st);
        }
        require(i==t.size()); string z(t); char* end=nullptr;
        long double x=strtold(z.c_str(),&end);require(isfinite(x));return x;
    }
    void end() {while(p<data.size()&&spacechar(data[p]))++p;require(p==data.size());}
};
inline vector<string> lines(const string& s) {
    vector<string> a; size_t i=0;
    while(i<s.size()) {size_t j=s.find('\n',i);if(j==string::npos)j=s.size();
        string t=s.substr(i,j-i);if(!t.empty()&&t.back()=='\r')t.pop_back();a.push_back(move(t));i=j+1;}
    return a;
}
inline double minimizing(double x,double a,double low) {
    if(x==0)return 100;
    if(low<=60)return max(0.0,low);
    return min(100.0,60+log(a/x));
}
inline double maximizing(double x,double a,double low) {
    if(low<=60)return max(0.0,low);
    require(x>0&&a>0);return min(100.0,60+log(x/a));
}
template<class F> int checker_main(int argc,char** argv,F run) {
    double score=0;
    try {require(argc==4);score=run(argv);require(isfinite(score));}catch(...){score=0;}
    cout<<setprecision(12)<<"POINTS "<<clamp(score,0.0,100.0)<<'\n';return 0;
}
struct DSU {
    vector<int> p,s;
    DSU(int n):p(n),s(n,1){iota(p.begin(),p.end(),0);}
    int find(int v){while(p[v]!=v){p[v]=p[p[v]];v=p[v];}return v;}
    bool join(int a,int b){a=find(a);b=find(b);if(a==b)return false;if(s[a]<s[b])swap(a,b);p[b]=a;s[a]+=s[b];return true;}
};
#endif
