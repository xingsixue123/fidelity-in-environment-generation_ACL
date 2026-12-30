#pragma once
#include <bits/stdc++.h>
using namespace std;
struct Scanner {
    FILE* f; char b[1<<16]; size_t p=0,n=0,total=0,limit;
    explicit Scanner(const char* path,size_t cap=128000000):f(fopen(path,"rb")),limit(cap){}
    ~Scanner(){if(f)fclose(f);}
    int get(){if(!f)return EOF;if(p==n){n=fread(b,1,sizeof(b),f);p=0;if(!n)return EOF;}if(++total>limit)return EOF;return (unsigned char)b[p++];}
    bool next(long long &v){int c;do{c=get();if(c==EOF)return false;}while(isspace(c));bool neg=false;if(c=='-'||c=='+'){neg=c=='-';c=get();}if(c<'0'||c>'9')return false;unsigned long long x=0;do{if(x>LLONG_MAX/10)return false;x=x*10+c-'0';if(x>(unsigned long long)LLONG_MAX)return false;c=get();}while(c>='0'&&c<='9');if(c!=EOF&&!isspace(c))return false;v=neg?-(long long)x:(long long)x;return true;}
    bool end(){int c;while((c=get())!=EOF)if(!isspace(c))return false;return total<=limit;}
};
inline double minscore(double x,double ref,double low){if(x==0)return 100;return low<=60?max(0.0,low):min(100.0,60+log(ref/x));}
inline void result(double p){cout<<setprecision(15)<<"POINTS "<<max(0.0,min(100.0,p))<<'\n';}
