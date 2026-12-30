#pragma once
#include <bits/stdc++.h>
using namespace std;
struct Invalid {};
inline void need(bool b) { if (!b) throw Invalid(); }
// Streaming, bounded parsing: no allocation proportional to an adversarial token.
class Reader {
    FILE* f;
    size_t used=0, limit;
public:
    explicit Reader(const char* path, size_t cap=128u*1024u*1024u):f(fopen(path,"rb")),limit(cap) { need(f); }
    ~Reader(){fclose(f);}
    int get(){need(++used<=limit); return getc_unlocked(f);}
    static bool ws(int c){return c==' '||c=='\n'||c=='\r'||c=='\t'||c=='\v'||c=='\f';}
    string token(size_t cap=128) {
        int c; do {c=get();} while(ws(c)); need(c!=EOF);
        string s;
        do {need(s.size()<cap);s.push_back(char(c));c=get();} while(c!=EOF&&!ws(c));
        return s;
    }
    long long integer(long long lo, long long hi) {
        string s=token(32); size_t i=0; bool neg=false;
        if(s[0]=='+'||s[0]=='-'){neg=s[0]=='-';i++;} need(i<s.size());
        unsigned long long v=0;
        for(;i<s.size();i++){need(s[i]>='0'&&s[i]<='9'); unsigned d=s[i]-'0';need(v<=(ULLONG_MAX-d)/10);v=v*10+d;}
        __int128 x=neg?-(__int128)v:(__int128)v;need(x>=lo&&x<=hi);return (long long)x;
    }
    long double real() {
        string s=token(128);size_t i=0;
        if(s[i]=='+'||s[i]=='-')i++;
        bool digits=false;
        while(i<s.size()&&isdigit((unsigned char)s[i])){digits=true;i++;}
        if(i<s.size()&&s[i]=='.'){i++;while(i<s.size()&&isdigit((unsigned char)s[i])){digits=true;i++;}}
        need(digits);
        if(i<s.size()&&(s[i]=='e'||s[i]=='E')){i++;if(i<s.size()&&(s[i]=='+'||s[i]=='-'))i++;size_t j=i;while(i<s.size()&&isdigit((unsigned char)s[i]))i++;need(i>j);}
        need(i==s.size());char* end; long double x=strtold(s.c_str(),&end);need(isfinite(x));return x;
    }
    void end(){int c;do{c=get();}while(ws(c));need(c==EOF);}
    // Returns false only at EOF before any character; strips a single CR before LF.
    bool line(string& s,size_t cap) {
        s.clear();int c=get();if(c==EOF)return false;
        while(c!=EOF&&c!='\n'){need(s.size()<cap);s.push_back(char(c));c=get();}
        if(!s.empty()&&s.back()=='\r')s.pop_back();return true;
    }
};
inline long double minimize_score(long double x,long double a,long double low) {
    if(x==0)return 100;
    if(low<=60)return max(0.L,low);
    return min(100.L,60+logl(a/x));
}
template<class F> int checked(int argc,char**argv,F f) {
    long double score=0;
    try{need(argc==4);score=f(argv);need(isfinite(score));}catch(...){score=0;}
    cout<<"POINTS "<<fixed<<setprecision(12)<<max(0.L,min(100.L,score))<<'\n';return 0;
}
struct DSU {
    vector<int> p,s;
    DSU(int n):p(n),s(n,1){iota(p.begin(),p.end(),0);}
    int find(int a){while(a!=p[a]){p[a]=p[p[a]];a=p[a];}return a;}
    bool join(int a,int b){a=find(a);b=find(b);if(a==b)return false;if(s[a]<s[b])swap(a,b);p[b]=a;s[a]+=s[b];return true;}
};
