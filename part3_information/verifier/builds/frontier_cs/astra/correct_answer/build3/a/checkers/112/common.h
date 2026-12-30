#pragma once
#include <bits/stdc++.h>
#include <sys/stat.h>
using namespace std;
struct Invalid {};
inline void require(bool b) { if (!b) throw Invalid(); }
// All contestant data is bounded before allocation. Only ASCII whitespace is ignored.
inline bool spacechar(int c) { return c==' ' || c=='\n' || c=='\r' || c=='\t' || c=='\v' || c=='\f'; }
struct Reader {
    FILE* f; char buf[65536]; size_t pos=0,len=0,used=0,limit;
    Reader(const char* path,size_t cap=128ull*1024*1024):limit(cap) {
        f=fopen(path,"rb"); require(f);
        struct stat st; if(fstat(fileno(f),&st)==0 && S_ISREG(st.st_mode) && (uint64_t)st.st_size>cap) { fclose(f); f=nullptr; throw Invalid(); }
    }
    ~Reader(){if(f)fclose(f);}
    int get(){
        if(pos==len){len=fread(buf,1,sizeof(buf),f);pos=0;if(!len)return EOF;}
        require(++used<=limit);return (unsigned char)buf[pos++];
    }
    string token(size_t cap=128){
        string s;int c;do{c=get();}while(spacechar(c));require(c!=EOF);
        do{require(s.size()<cap);s.push_back(char(c));c=get();}while(c!=EOF&&!spacechar(c));
        return s;
    }
    long long integer(long long lo,long long hi){
        string s=token(64);size_t i=0;bool neg=false;
        if(s[0]=='+'||s[0]=='-'){neg=s[0]=='-';i++;}require(i<s.size());
        unsigned long long x=0, bound=neg?(1ull<<63):LLONG_MAX;
        for(;i<s.size();i++){require(s[i]>='0'&&s[i]<='9');unsigned d=s[i]-'0';require(x<=(bound-d)/10);x=x*10+d;}
        long long v=neg?(x==(1ull<<63)?LLONG_MIN:-(long long)x):(long long)x;
        require(v>=lo&&v<=hi);return v;
    }
    long double real(){
        string s=token();size_t i=0; if(s[i]=='+'||s[i]=='-')i++;
        bool digit=false;while(i<s.size()&&isdigit((unsigned char)s[i])){i++;digit=true;}
        if(i<s.size()&&s[i]=='.'){i++;while(i<s.size()&&isdigit((unsigned char)s[i])){i++;digit=true;}}
        require(digit);
        if(i<s.size()&&(s[i]=='e'||s[i]=='E')){i++;if(i<s.size()&&(s[i]=='+'||s[i]=='-'))i++;size_t b=i;while(i<s.size()&&isdigit((unsigned char)s[i]))i++;require(i>b);}
        require(i==s.size());char* end;errno=0;long double x=strtold(s.c_str(),&end);require(isfinite(x));return x;
    }
    bool line(string& s,size_t cap){
        s.clear();int c=get();if(c==EOF)return false;
        while(c!=EOF&&c!='\n'){require(s.size()<cap);s.push_back(char(c));c=get();}
        if(!s.empty()&&s.back()=='\r')s.pop_back();
        return true;
    }
    void end(){int c;while((c=get())!=EOF)require(spacechar(c));}
};
inline long double minimize_score(long double x,long double a,long double low){
    if(x==0)return 100;
    if(low<=60)return max((long double)0,low);
    return min((long double)100,60+logl(a/x));
}
template<class F> int checker_main(int argc,char** argv,F fn){
    long double score=0;
    try{require(argc==4);score=fn(argv);if(!isfinite(score))score=0;}catch(...){score=0;}
    cout<<fixed<<setprecision(12)<<"POINTS "<<max((long double)0,min((long double)100,score))<<'\n';return 0;
}
