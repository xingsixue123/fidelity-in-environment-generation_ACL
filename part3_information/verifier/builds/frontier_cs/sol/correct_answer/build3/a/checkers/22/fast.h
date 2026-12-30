#pragma once
#include <bits/stdc++.h>
using namespace std;
struct Scan {
    FILE* f; int ch=0; bool fail=false; size_t bytes=0;
    Scan(const char* path){f=fopen(path,"rb");if(!f)fail=true;}
    ~Scan(){if(f)fclose(f);}
    int get(){if(!f||++bytes>64*1024*1024){fail=true;return EOF;}return fgetc(f);}
    bool num(long long &v){
        if(fail)return false; do{ch=get();}while(ch!=EOF && ch<=32);
        if(ch==EOF)return false; bool neg=false;
        if(ch=='-'||ch=='+'){neg=ch=='-';ch=get();}
        if(ch<'0'||ch>'9'){fail=true;return false;}
        v=0;int len=0;
        do{if(++len>18){fail=true;return false;}v=v*10+ch-'0';ch=get();}while(ch>='0'&&ch<='9');
        if(ch!=EOF && ch>32){fail=true;return false;}
        if(neg)v=-v;return true;
    }
    bool end(){if(fail)return false;do{ch=get();}while(ch!=EOF&&ch<=32);return ch==EOF&&!fail;}
};
inline void result(double x){if(!isfinite(x))x=0;printf("POINTS %.12f\n",max(0.,min(100.,x)));}
inline double minscore(double x,double a,double L){if(x==0)return 100;if(L<=60)return max(0.,L);return min(100.,60+log(a/x));}
