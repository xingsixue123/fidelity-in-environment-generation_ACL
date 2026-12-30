#pragma once
#include <bits/stdc++.h>
using namespace std;
struct Invalid {};
inline void require(bool b) { if (!b) throw Invalid(); }
inline string read_file(const char* path, size_t cap=64u*1024*1024) {
    ifstream f(path, ios::binary); require(bool(f));
    f.seekg(0,ios::end); auto n=f.tellg(); require(n>=0 && (uint64_t)n<=cap);
    string s((size_t)n,'\0'); f.seekg(0); if(n) require(bool(f.read(s.data(),n))); return s;
}
inline bool space(unsigned char c) { return c==' '||c=='\n'||c=='\r'||c=='\t'||c=='\v'||c=='\f'; }
struct Reader {
    string s; size_t p=0;
    explicit Reader(const char* path,size_t cap=64u*1024*1024):s(read_file(path,cap)){}
    void ws(){while(p<s.size() && space(s[p])) ++p;}
    string token(size_t cap=128){ws();size_t b=p;while(p<s.size()&&!space(s[p])) {require(p-b<cap);++p;}require(p>b);return s.substr(b,p-b);}
    long long integer(long long lo, long long hi) {
        string t=token(24); size_t i=0; bool neg=false;
        if(t[i]=='-'||t[i]=='+'){neg=t[i]=='-';++i;} require(i<t.size());
        uint64_t x=0, lim=neg?(uint64_t(1)<<63):uint64_t(LLONG_MAX);
        for(;i<t.size();++i){require(t[i]>='0'&&t[i]<='9');unsigned d=t[i]-'0';require(x<=(lim-d)/10);x=x*10+d;}
        long long v=neg?(x==(uint64_t(1)<<63)?LLONG_MIN:-(long long)x):(long long)x;
        require(v>=lo&&v<=hi);return v;
    }
    long double real(){string t=token();
        // Decimal floating point only; no NaN, infinity, hex, or partial tokens.
        size_t i=0;if(t[i]=='+'||t[i]=='-')++i;bool digits=false;
        while(i<t.size()&&isdigit((unsigned char)t[i])){++i;digits=true;}
        if(i<t.size()&&t[i]=='.'){++i;while(i<t.size()&&isdigit((unsigned char)t[i])){++i;digits=true;}}
        require(digits);
        if(i<t.size()&&(t[i]=='e'||t[i]=='E')){++i;if(i<t.size()&&(t[i]=='+'||t[i]=='-'))++i;size_t b=i;while(i<t.size()&&isdigit((unsigned char)t[i]))++i;require(i>b);}
        require(i==t.size()); char* end=nullptr;errno=0;long double v=strtold(t.c_str(),&end);require(isfinite(v)&&errno!=ERANGE);return v;
    }
    void end(){ws();require(p==s.size());}
};
inline vector<string> lines(string s) {
    vector<string> v;size_t p=0;
    while(p<s.size()){size_t e=s.find('\n',p);if(e==string::npos)e=s.size();string t=s.substr(p,e-p);if(!t.empty()&&t.back()=='\r')t.pop_back();v.push_back(move(t));p=e+1;}return v;
}
inline double minimizing(double x,double a,double low){if(x==0)return 100;return low<=60?max(0.0,low):min(100.0,60+log(a/x));}
template<class F> int run_checker(int argc,char**argv,F f){
    double score=0;try{require(argc==4);score=f(argv);if(!isfinite(score))score=0;}catch(...){score=0;}
    cout<<fixed<<setprecision(12)<<"POINTS "<<clamp(score,0.0,100.0)<<'\n';return 0;
}
struct DSU {vector<int>p,z;DSU(int n):p(n),z(n,1){iota(p.begin(),p.end(),0);}int root(int x){while(x!=p[x])x=p[x]=p[p[x]];return x;}bool join(int a,int b){a=root(a);b=root(b);if(a==b)return false;if(z[a]<z[b])swap(a,b);p[b]=a;z[a]+=z[b];return true;}};
