#ifndef SCORING_COMMON_HPP
#define SCORING_COMMON_HPP
#include <bits/stdc++.h>
#include <sys/stat.h>
using namespace std;
struct Rejected : exception {};
inline void require(bool b) { if (!b) throw Rejected(); }
class Reader {
    FILE *f=nullptr; char buf[65536]; size_t pos=0,len=0,total=0;
    int peek() { if(pos==len){len=fread(buf,1,sizeof(buf),f);pos=0;total+=len;require(total<=128ULL*1024*1024);if(!len)return EOF;}return (unsigned char)buf[pos]; }
    int get(){int c=peek();if(c!=EOF)++pos;return c;}
    static bool space(int c){return c==' '||c=='\t'||c=='\n'||c=='\r'||c=='\f'||c=='\v';}
public:
    explicit Reader(const char *path){f=fopen(path,"rb");require(f);struct stat s;if(!fstat(fileno(f),&s)&&S_ISREG(s.st_mode))require(s.st_size<=128LL*1024*1024);}
    ~Reader(){if(f)fclose(f);}
    Reader(const Reader&)=delete;
    string token(size_t limit=256){while(space(peek()))get();require(peek()!=EOF);string s;while(peek()!=EOF&&!space(peek())){require(s.size()<limit);s.push_back((char)get());}return s;}
    long long integer(){string s=token(32);size_t i=0;bool neg=false;if(s[0]=='+'||s[0]=='-'){neg=s[0]=='-';++i;}require(i<s.size());unsigned long long v=0,lim=neg?(1ULL<<63):LLONG_MAX;for(;i<s.size();i++){require(s[i]>='0'&&s[i]<='9');unsigned d=s[i]-'0';require(v<=(lim-d)/10);v=v*10+d;}if(neg){if(v==(1ULL<<63))return LLONG_MIN;return -(long long)v;}return (long long)v;}
    int bounded(int lo,int hi){long long v=integer();require(v>=lo&&v<=hi);return (int)v;}
    double real(){string s=token();char *end=nullptr;double v=strtod(s.c_str(),&end);require(end==s.c_str()+s.size()&&end!=s.c_str()&&isfinite(v));return v;}
    void end(){while(space(peek()))get();require(peek()==EOF);}
};
inline double upper(double ratio){require(ratio>0);return min(100.0,60.0+log(ratio));}
inline double maximize(double x,double ref){require(ref>0);return x<=ref?60*x/ref:upper(x/ref);}
inline void points(double p){if(!isfinite(p))p=0;cout<<fixed<<setprecision(12)<<"POINTS "<<clamp(p,0.0,100.0)<<'\n';}
template<class F> int checked_main(int argc,char **argv,F score){try{require(argc==4);points(score(argv));}catch(...){points(0);}return 0;}
#endif
