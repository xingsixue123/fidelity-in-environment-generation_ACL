#ifndef CONTEST_SCORING_COMMON_HPP
#define CONTEST_SCORING_COMMON_HPP
#include <bits/stdc++.h>
using namespace std;
struct Invalid {};
inline void require(bool b) { if (!b) throw Invalid{}; }
inline bool ws(unsigned char c) { return c==' ' || (c>=9 && c<=13); }
inline string read_file(const char* path, size_t limit=64u*1024*1024) {
    ifstream f(path, ios::binary); require(bool(f));
    f.seekg(0, ios::end); auto n=f.tellg(); require(n>=0 && uint64_t(n)<=limit);
    string s(size_t(n), '\0'); f.seekg(0); if(n) { f.read(s.data(), n); require(bool(f)); } return s;
}
struct Reader {
    string s; size_t p=0;
    Reader(const char* path, size_t limit=64u*1024*1024): s(read_file(path,limit)) {}
    void skip() { while(p<s.size() && ws(s[p])) ++p; }
    string token(size_t limit=128) {
        skip(); size_t b=p; while(p<s.size() && !ws(s[p])) { require(p-b<limit); ++p; }
        require(p>b); return s.substr(b,p-b);
    }
    long long integer(long long lo, long long hi) {
        string t=token(32); size_t i=0; bool neg=false;
        if(t[i]=='+' || t[i]=='-') { neg=t[i]=='-'; ++i; } require(i<t.size());
        uint64_t v=0; for(;i<t.size();++i) { require(t[i]>='0' && t[i]<='9'); int d=t[i]-'0'; require(v<=(uint64_t(LLONG_MAX)-d)/10); v=v*10+d; }
        long long x=neg?-static_cast<long long>(v):static_cast<long long>(v); require(x>=lo && x<=hi); return x;
    }
    long double real() {
        string t=token(128); size_t i=0; if(t[i]=='+'||t[i]=='-') ++i;
        bool digit=false; while(i<t.size()&&isdigit((unsigned char)t[i])) {digit=true;++i;}
        if(i<t.size()&&t[i]=='.') {++i;while(i<t.size()&&isdigit((unsigned char)t[i])) {digit=true;++i;}}
        require(digit); if(i<t.size()&&(t[i]=='e'||t[i]=='E')) {++i;if(i<t.size()&&(t[i]=='+'||t[i]=='-'))++i;size_t b=i;while(i<t.size()&&isdigit((unsigned char)t[i]))++i;require(i>b);}
        require(i==t.size()); char* end=nullptr; errno=0; long double x=strtold(t.c_str(),&end); require(isfinite(x) && errno!=ERANGE && end==t.c_str()+t.size()); return x;
    }
    void end() { skip(); require(p==s.size()); }
};
inline vector<string> lines(const string& s) {
    vector<string> v; size_t p=0; while(p<s.size()) {size_t q=s.find('\n',p);if(q==string::npos)q=s.size();string t=s.substr(p,q-p);if(!t.empty()&&t.back()=='\r')t.pop_back();v.push_back(t);p=q+1;}return v;
}
inline long double minimize_score(long double x,long double a,long double low) {
    if(x==0)return 100;
    if(low<=60)return max(0.L,low);
    return min(100.L,60+logl(a/x));
}
inline long double maximize_score(long double x,long double a,long double low) {
    if(low<=60)return max(0.L,low);
    require(x>0 && a>0);
    return min(100.L,60+logl(x/a));
}
template<class F> int run_checker(int argc,char** argv,F f) {
    long double score=0;try {require(argc==4);score=f(argv);require(isfinite(score));}catch(...){score=0;}
    cout<<fixed<<setprecision(12)<<"POINTS "<<max(0.L,min(100.L,score))<<'\n';return 0;
}
struct DSU {
    vector<int> p,s; DSU(int n):p(n),s(n,1){iota(p.begin(),p.end(),0);}
    int find(int x){while(x!=p[x]){p[x]=p[p[x]];x=p[x];}return x;}
    bool join(int a,int b){a=find(a);b=find(b);if(a==b)return false;if(s[a]<s[b])swap(a,b);p[b]=a;s[a]+=s[b];return true;}
};
#endif
