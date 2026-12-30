#pragma once
#include <bits/stdc++.h>
using namespace std;
struct Invalid {};
struct GraderError { string message; };
inline void need(bool b) { if (!b) throw Invalid{}; }
inline bool spacec(int c) { return c==' '||c=='\t'||c=='\n'||c=='\r'||c=='\v'||c=='\f'; }
// Bounded streaming reader: adversarial files never get loaded into memory.
class Reader {
    FILE* f; unsigned char buf[65536]; size_t pos=0, len=0, total=0;
    static constexpr size_t LIMIT=128ull*1024*1024;
public:
    Reader(const char* path) { f=fopen(path,"rb"); if(!f) throw GraderError{string("Cannot open ")+path}; }
    ~Reader(){ if(f) fclose(f); }
    int peek() {
        if(pos==len) {
            len=fread(buf,1,sizeof(buf),f); pos=0; total+=len;
            need(total<=LIMIT);
            if(!len) { if(ferror(f)) throw GraderError{"File read failed"}; return EOF; }
        }
        return buf[pos];
    }
    int get(){ int c=peek(); if(c!=EOF) ++pos; return c; }
    void ws(){ while(spacec(peek())) get(); }
    bool end(){ ws(); return peek()==EOF; }
    long long integer(long long lo, long long hi) {
        ws(); int c=get(); bool neg=false;
        if(c=='-'||c=='+'){ neg=c=='-'; c=get(); }
        need(c>='0'&&c<='9'); unsigned long long v=0;
        do { unsigned d=c-'0'; need(v<=(ULLONG_MAX-d)/10); v=v*10+d; c=peek();
             if(c<'0'||c>'9') break;
             get(); } while(true);
        need(c==EOF||spacec(c));
        long long a;
        if(neg) { need(v<=1ull+LLONG_MAX); a=v==1ull+LLONG_MAX?LLONG_MIN:-(long long)v; }
        else { need(v<=LLONG_MAX); a=(long long)v; }
        need(a>=lo&&a<=hi); return a;
    }
    string token(size_t cap=256){ ws(); string s; while(peek()!=EOF&&!spacec(peek())){ need(s.size()<cap); s+=(char)get(); } need(!s.empty()); return s; }
    long double real(){
        string s=token(); size_t i=0;
        if(s[i]=='+'||s[i]=='-') ++i;
        bool digit=false;
        while(i<s.size()&&isdigit((unsigned char)s[i])){digit=true;++i;}
        if(i<s.size()&&s[i]=='.'){++i;while(i<s.size()&&isdigit((unsigned char)s[i])){digit=true;++i;}}
        need(digit);
        if(i<s.size()&&(s[i]=='e'||s[i]=='E')){
            ++i;if(i<s.size()&&(s[i]=='+'||s[i]=='-'))++i;
            size_t start=i;while(i<s.size()&&isdigit((unsigned char)s[i]))++i;need(i>start);
        }
        need(i==s.size()); char* end=nullptr; errno=0;
        long double v=strtold(s.c_str(),&end);need(isfinite(v)&&*end==0);return v;
    }
    // Returns false only if EOF occurred before any byte. CRLF is normalized.
    bool line(string& s,size_t cap,bool* tooLong=nullptr){
        s.clear(); if(tooLong)*tooLong=false; if(peek()==EOF)return false;
        int c;while((c=get())!=EOF&&c!='\n'){
            if(s.size()<cap) s+=(char)c;
            else if(tooLong) *tooLong=true; else throw Invalid{};
        }
        if(c=='\n'&&!s.empty()&&s.back()=='\r') s.pop_back();
        return true;
    }
};
inline double minimizing(double x,double a,double low){
    if(x==0)return 100;
    if(low<=60)return max(0.0,low);
    return min(100.0,60+log(a/x));
}
inline double maximizing(double x,double a,double low){
    if(low<=60)return max(0.0,low);
    return min(100.0,60+log(x/a));
}
template<class F> int checkedMain(int argc,char**argv,F grade){
    if(argc!=4){cerr<<"GRADER ERROR: expected input output reference paths\n";return 2;}
    try {
        Reader in(argv[1]),out(argv[2]); double p=grade(in,out,argv[3]);
        if(!isfinite(p))throw GraderError{"Non-finite score"};
        cout<<setprecision(15)<<"POINTS "<<clamp(p,0.0,100.0)<<'\n';return 0;
    } catch(const Invalid&){cout<<"POINTS 0\n";return 0;}
      catch(const GraderError&e){cerr<<"GRADER ERROR: "<<e.message<<'\n';return 2;}
      catch(const exception&e){cerr<<"Rejected: "<<e.what()<<'\n';cout<<"POINTS 0\n";return 0;}
}
struct DSU {
    vector<int> p,sz;
    DSU(int n):p(n),sz(n,1){iota(p.begin(),p.end(),0);}
    int find(int a){while(a!=p[a])a=p[a]=p[p[a]];return a;}
    bool join(int a,int b){a=find(a);b=find(b);if(a==b)return false;if(sz[a]<sz[b])swap(a,b);p[b]=a;sz[a]+=sz[b];return true;}
};
