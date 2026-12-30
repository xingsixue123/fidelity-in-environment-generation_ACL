#pragma once
#include <bits/stdc++.h>
using namespace std;
struct Invalid {};
inline void need(bool b) { if (!b) throw Invalid(); }
struct Budget {
    clock_t cpu=clock();
    chrono::steady_clock::time_point wall=chrono::steady_clock::now();
    bool available() const {
        return double(clock()-cpu)/CLOCKS_PER_SEC<8.0 &&
            chrono::duration<double>(chrono::steady_clock::now()-wall).count()<14.0;
    }
};
// Bounded streaming input: no allocation depends on an unchecked output token.
struct Reader {
    FILE *f; size_t bytes=0, limit; int held=-2;
    Reader(const char *p, size_t cap=128ull<<20):f(fopen(p,"rb")),limit(cap){need(f);}
    ~Reader(){if(f)fclose(f);}
    int get(){if(held!=-2){int c=held;held=-2;return c;} need(bytes++<limit);return fgetc(f);}
    static bool ws(int c){return c==' '||c=='\n'||c=='\r'||c=='\t'||c=='\v'||c=='\f';}
    string token(size_t cap=128){string s;int c;do{c=get();}while(ws(c));need(c!=EOF);do{need(s.size()<cap);s+=char(c);c=get();}while(c!=EOF&&!ws(c));return s;}
    long long integer(long long lo,long long hi){auto s=token(32);size_t i=0;bool neg=false;if(s[0]=='-'||s[0]=='+'){neg=s[0]=='-';i++;}need(i<s.size());__int128 v=0;for(;i<s.size();i++){need(s[i]>='0'&&s[i]<='9');v=v*10+s[i]-'0';need(v<=(__int128)LLONG_MAX+1);}if(neg)v=-v;need(v>=lo&&v<=hi);return (long long)v;}
    long double real(){auto s=token();char *e;errno=0;long double x=strtold(s.c_str(),&e);need(e==s.c_str()+s.size()&&e!=s.c_str()&&isfinite(x)&&errno!=ERANGE);return x;}
    bool line(string &s,size_t cap){s.clear();int c=get();if(c==EOF)return false;while(c!=EOF&&c!='\n'){need(s.size()<cap+1);s+=char(c);c=get();}if(!s.empty()&&s.back()=='\r')s.pop_back();need(s.size()<=cap);return true;}
    void end(){int c;do{c=get();}while(ws(c));need(c==EOF);}
};
inline double minimize_score(double x,double a,double low){if(x==0)return 100;return low<=60?max(0.0,low):min(100.0,60+log(a/x));}
inline double maximize_score(double x,double a,double low){return low<=60?max(0.0,low):min(100.0,60+log(x/a));}
inline int finish(function<double()> run){double p=0;try{p=run();}catch(...){p=0;}if(!isfinite(p))p=0;cout<<fixed<<setprecision(12)<<"POINTS "<<clamp(p,0.0,100.0)<<'\n';return 0;}
struct DSU{vector<int> p,s;DSU(int n):p(n),s(n,1){iota(p.begin(),p.end(),0);}int root(int a){while(p[a]!=a){p[a]=p[p[a]];a=p[a];}return a;}bool join(int a,int b){a=root(a);b=root(b);if(a==b)return false;if(s[a]<s[b])swap(a,b);p[b]=a;s[a]+=s[b];return true;}};
