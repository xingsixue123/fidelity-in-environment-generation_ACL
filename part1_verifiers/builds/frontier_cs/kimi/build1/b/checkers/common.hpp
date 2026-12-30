#pragma once
#include <bits/stdc++.h>
using namespace std;
struct Reader {
    FILE *f; char buf[1<<16]; int p=0,n=0; string tok;
    explicit Reader(const char *path){f=fopen(path,"rb");}
    ~Reader(){if(f)fclose(f);}
    bool next(){tok.clear();int c;
        do{if(p==n){n=fread(buf,1,sizeof buf,f);p=0;if(!n)return false;}c=buf[p++];}while(c==' '||c=='\n'||c=='\r'||c=='\t'||c=='\v'||c=='\f');
        do{if(tok.size()>4096)return false;tok.push_back(char(c));if(p==n){n=fread(buf,1,sizeof buf,f);p=0;if(!n){c=-1;break;}}c=buf[p++];}while(!(c==' '||c=='\n'||c=='\r'||c=='\t'||c=='\v'||c=='\f'));
        return true;
    }
    bool integer(long long &v){if(!next())return false;char *e;errno=0;v=strtoll(tok.c_str(),&e,10);return e==tok.c_str()+tok.size()&&errno!=ERANGE;}
    bool real(double &v){if(!next())return false;char *e;errno=0;v=strtod(tok.c_str(),&e,10);return e==tok.c_str()+tok.size()&&errno!=ERANGE&&isfinite(v);}
    bool done(){return !next();}
};
inline double maximize(double x,double a,double low){if(!(x>0)||!(a>0))return 0;if(low<=60)return max(0.0,low);return min(100.0,60+log(x/a));}
inline double minimize(double x,double a,double low){if(x==0)return 100;if(!(x>0)||!(a>0))return 0;if(low<=60)return max(0.0,low);return min(100.0,60+log(a/x));}
inline int finish(double p){if(!isfinite(p))p=0;p=max(0.0,min(100.0,p));printf("POINTS %.12f\n",p);return 0;}
#define GUARD try
#define ENDGUARD catch(...){return finish(0);}
