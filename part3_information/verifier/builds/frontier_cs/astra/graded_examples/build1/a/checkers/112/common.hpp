#pragma once
#include <bits/stdc++.h>
#include <sys/stat.h>
using namespace std;
struct Invalid {};
inline void require(bool b) { if (!b) throw Invalid{}; }
inline void points(double p) {
    if (!isfinite(p)) p=0;
    cout << "POINTS " << fixed << setprecision(9) << clamp(p,0.0,100.0) << '\n';
}
inline double minimizing(double x,double a,double low) {
    if (x==0) return 100;
    if (low<=60) return max(0.0,low);
    return min(100.0,60+log(a/x));
}
struct Reader {
    FILE *f=nullptr;
    static constexpr size_t BS=65536;
    char buf[BS]; size_t pos=0,sz=0,used=0,cap;bool prefix;
    Reader(const char *path,size_t limit=128u*1024*1024,bool prefixOnly=false):cap(limit),prefix(prefixOnly) {
        f=fopen(path,"rb");require(f);
        struct stat st{}; if(!prefix && fstat(fileno(f),&st)==0 && S_ISREG(st.st_mode)) require(uint64_t(st.st_size)<=cap);
    }
    ~Reader(){if(f)fclose(f);}
    int get(){
        if(prefix&&used>=cap)return EOF;
        if(pos==sz){sz=fread(buf,1,BS,f);pos=0;if(!sz)return EOF;}
        require(++used<=cap);return (unsigned char)buf[pos++];
    }
    static bool ws(int c){return c==' '||c=='\n'||c=='\r'||c=='\t'||c=='\v'||c=='\f';}
    string token(size_t limit=128){
        string s;int c;do{c=get();}while(ws(c));require(c!=EOF);
        do{require(s.size()<limit);s.push_back(char(c));c=get();}while(c!=EOF&&!ws(c));return s;
    }
    long long integer(long long lo,long long hi){
        int c;do{c=get();}while(ws(c));require(c!=EOF);
        bool neg=c=='-';if(c=='-'||c=='+')c=get();
        require(c>='0'&&c<='9');unsigned long long v=0;int len=0;
        while(c>='0'&&c<='9'){
            require(++len<=20);require(v<=(uint64_t(LLONG_MAX)-(c-'0'))/10);
            v=v*10+(c-'0');c=get();
        }
        require(c==EOF||ws(c));long long x=neg?-(long long)v:(long long)v;require(x>=lo&&x<=hi);return x;
    }
    double real(){
        string s=token();
        // Decimal/scientific notation only: no NaN, infinity or C hex floats.
        size_t i=0;if(s[i]=='+'||s[i]=='-')++i;bool digit=false;
        while(i<s.size()&&isdigit((unsigned char)s[i])){digit=true;++i;}
        if(i<s.size()&&s[i]=='.'){++i;while(i<s.size()&&isdigit((unsigned char)s[i])){digit=true;++i;}}
        require(digit);
        if(i<s.size()&&(s[i]=='e'||s[i]=='E')){++i;if(i<s.size()&&(s[i]=='+'||s[i]=='-'))++i;size_t j=i;while(i<s.size()&&isdigit((unsigned char)s[i]))++i;require(i>j);}
        require(i==s.size());char *e;double x=strtod(s.c_str(),&e);require(isfinite(x)&&*e==0);return x;
    }
    bool line(string &s,size_t limit){
        s.clear();int c=get();if(c==EOF)return false;
        while(c!=EOF&&c!='\n'){require(s.size()<=limit);s.push_back(char(c));c=get();}
        if(!s.empty()&&s.back()=='\r')s.pop_back();require(s.size()<=limit);return true;
    }
    void end(){int c;do{c=get();}while(ws(c));require(c==EOF);}
};
struct DSU{
    vector<int> p;DSU(int n):p(n,-1){}
    int find(int x){while(p[x]>=0){if(p[p[x]]>=0)p[x]=p[p[x]];x=p[x];}return x;}
    bool join(int a,int b){a=find(a);b=find(b);if(a==b)return false;if(p[a]>p[b])swap(a,b);p[a]+=p[b];p[b]=a;return true;}
};
