#pragma once
#include <bits/stdc++.h>
using namespace std;
struct Invalid {};
void require(bool v) { if (!v) throw Invalid(); }
struct Reader {
    FILE* f; char buf[65536]; size_t at=0, sz=0, total=0, cap;
    Reader(const char* path, size_t limit=128ull*1024*1024):cap(limit) { f=fopen(path,"rb"); require(f); }
    ~Reader(){if(f) fclose(f);}
    int get(){ if(at==sz){sz=fread(buf,1,sizeof(buf),f);at=0; if(!sz) return -1;} require(++total<=cap); return (unsigned char)buf[at++]; }
    static bool ws(int c){return c==' ' || (c>=9&&c<=13);}
    string token(size_t maxlen=128){string s;int c;do{c=get();}while(ws(c));require(c!=-1);do{require(s.size()<maxlen);s+=(char)c;c=get();}while(c!=-1&&!ws(c));return s;}
    long long integer(long long lo, long long hi){
        int c;do{c=get();}while(ws(c));require(c!=-1);bool neg=false;if(c=='-'||c=='+'){neg=c=='-';c=get();}
        require(c>='0'&&c<='9');unsigned long long v=0;int digits=0;
        do{require(++digits<=20);unsigned d=c-'0';require(v<=(9223372036854775807ull-d)/10);v=v*10+d;c=get();}while(c>='0'&&c<='9');
        require(c==-1||ws(c));long long x=neg?-(long long)v:(long long)v;require(x>=lo&&x<=hi);return x;
    }
    long double real(){string s=token(); // Decimal syntax only, no NaN, infinity, or hex floats.
        size_t i=0;if(s[i]=='+'||s[i]=='-')++i;bool digit=false;while(i<s.size()&&isdigit((unsigned char)s[i])){digit=true;++i;}
        if(i<s.size()&&s[i]=='.'){++i;while(i<s.size()&&isdigit((unsigned char)s[i])){digit=true;++i;}}require(digit);
        if(i<s.size()&&(s[i]=='e'||s[i]=='E')){++i;if(i<s.size()&&(s[i]=='+'||s[i]=='-'))++i;size_t j=i;while(i<s.size()&&isdigit((unsigned char)s[i]))++i;require(i>j);}require(i==s.size());
        char* e=nullptr;errno=0;long double x=strtold(s.c_str(),&e);require(isfinite(x)&&e==s.c_str()+s.size());return x;
    }
    void end(){int c;while((c=get())!=-1)require(ws(c));}
    bool line(string& s,size_t maxlen=4096){s.clear();int c=get();if(c==-1)return false;while(c!=-1&&c!='\n'){require(s.size()<maxlen+1);s+=(char)c;c=get();}if(!s.empty()&&s.back()=='\r')s.pop_back();require(s.size()<=maxlen);return true;}
};
struct DSU{vector<int> p,s;DSU(int n):p(n),s(n,1){iota(p.begin(),p.end(),0);}int find(int a){while(a!=p[a]){p[a]=p[p[a]];a=p[a];}return a;}bool join(int a,int b){a=find(a);b=find(b);if(a==b)return false;if(s[a]<s[b])swap(a,b);p[b]=a;s[a]+=s[b];return true;}};
long double score_min(long double x,long double a,long double low){if(x==0)return 100;if(low<=60)return max(0.L,low);return min(100.L,60+logl(a/x));}
void points(long double x){if(!isfinite(x))x=0;cout<<fixed<<setprecision(12)<<"POINTS "<<max(0.L,min(100.L,x))<<'\n';}
template<class F> int guarded(int argc,char** argv,F fn){try{require(argc==4);points(fn(argv));}catch(...){points(0);}return 0;}
