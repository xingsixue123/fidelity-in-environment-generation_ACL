#pragma once
#include <bits/stdc++.h>
#include <sys/stat.h>
using namespace std;

struct Invalid {};
struct GraderError { string message; };
inline void require(bool ok) { if (!ok) throw Invalid{}; }
inline bool white(int c) { return c==' ' || c=='\t' || c=='\n' || c=='\r' || c=='\v' || c=='\f'; }

// Bounded, streaming parsing: no allocation depends on an unchecked output value.
struct Reader {
    FILE *f; size_t used=0, limit; int held=-2;
    explicit Reader(const char *path, size_t cap=64ull<<20):limit(cap) {
        f=fopen(path,"rb"); require(f);
        struct stat st{};
        if (fstat(fileno(f), &st)==0 && S_ISREG(st.st_mode) && uint64_t(st.st_size)>limit) {
            fclose(f); f=nullptr; throw Invalid{};
        }
    }
    ~Reader() { if(f) fclose(f); }
    int get() {
        if(held!=-2) { int c=held; held=-2; return c; }
        int c=getc_unlocked(f);
        if(c!=EOF) require(++used<=limit);
        else require(!ferror(f));
        return c;
    }
    void put(int c) { held=c; }
    string token(size_t maxlen=64) {
        string s; int c;
        do { c=get(); } while(white(c));
        require(c!=EOF);
        do { require(s.size()<maxlen); s.push_back(char(c)); c=get(); } while(c!=EOF && !white(c));
        return s;
    }
    long long integer(long long lo=LLONG_MIN, long long hi=LLONG_MAX) {
        string s=token(); size_t i=0; bool neg=false;
        if(s[i]=='+' || s[i]=='-') { neg=s[i]=='-'; ++i; }
        require(i<s.size());
        unsigned long long v=0, cap=neg?(1ull<<63):LLONG_MAX;
        for(;i<s.size();++i) { require(s[i]>='0'&&s[i]<='9'); unsigned d=s[i]-'0'; require(v<=(cap-d)/10); v=v*10+d; }
        long long x=neg?(v==(1ull<<63)?LLONG_MIN:-static_cast<long long>(v)):static_cast<long long>(v);
        require(x>=lo && x<=hi); return x;
    }
    long double real() {
        string s=token(128); size_t i=0;
        if(s[i]=='+'||s[i]=='-') ++i;
        bool digit=false;
        while(i<s.size()&&isdigit((unsigned char)s[i])) {digit=true;++i;}
        if(i<s.size()&&s[i]=='.') {++i;while(i<s.size()&&isdigit((unsigned char)s[i])) {digit=true;++i;}}
        require(digit);
        if(i<s.size()&&(s[i]=='e'||s[i]=='E')) {
            ++i; if(i<s.size()&&(s[i]=='+'||s[i]=='-'))++i;
            size_t start=i; while(i<s.size()&&isdigit((unsigned char)s[i]))++i; require(i>start);
        }
        require(i==s.size()); char *end=nullptr;
        long double v=strtold(s.c_str(),&end); require(isfinite(v)&&end==s.c_str()+s.size()); return v;
    }
    bool line(string &s, size_t cap) {
        s.clear(); int c=get(); if(c==EOF)return false;
        while(c!=EOF && c!='\n') { require(s.size()<cap); s.push_back(char(c)); c=get(); }
        if(c=='\n'&&!s.empty()&&s.back()=='\r')s.pop_back();
        return true;
    }
    void end() { int c; while((c=get())!=EOF)require(white(c)); }
};
inline double minimize_score(double x,double ref,double low) {
    if(x==0)return 100;
    if(low<=60)return max(0.0,low);
    return min(100.0,60+log(ref/x));
}
inline double maximize_score(double x,double ref,double low) {
    if(low<=60)return max(0.0,low);
    return min(100.0,60+log(x/ref));
}
struct DSU {
    vector<int> p,s;
    explicit DSU(int n):p(n),s(n,1){iota(p.begin(),p.end(),0);}
    int find(int a){while(a!=p[a]){p[a]=p[p[a]];a=p[a];}return a;}
    bool join(int a,int b){a=find(a);b=find(b);if(a==b)return false;if(s[a]<s[b])swap(a,b);p[b]=a;s[a]+=s[b];return true;}
};
double check(const char*,const char*,const char*);
int main(int argc,char **argv) {
    if(argc!=4){cerr<<"GRADER_ERROR: expected input, output, reference paths\n";return 2;}
    try {
        double p=check(argv[1],argv[2],argv[3]);
        if(!isfinite(p))throw GraderError{"non-finite score"};
        cout<<fixed<<setprecision(12)<<"POINTS "<<clamp(p,0.0,100.0)<<'\n';
    } catch(const Invalid&) {cout<<"POINTS 0\n";}
      catch(const GraderError &e){cerr<<"GRADER_ERROR: "<<e.message<<'\n';return 2;}
      catch(const exception &e){cerr<<"GRADER_ERROR: "<<e.what()<<'\n';return 2;}
    return 0;
}
