#pragma once
#include <bits/stdc++.h>
#include <sys/stat.h>
using namespace std;
inline bool tooLarge(const char* path,long long limit){struct stat s;return stat(path,&s)!=0 || s.st_size>limit;}
struct Scan {
    FILE* f;
    unsigned char buf[1<<16];
    size_t pos=0,len=0;
    bool bad=false;
    Scan(const char* path) { f=fopen(path,"rb"); if(!f) bad=true; }
    ~Scan(){if(f) fclose(f);}
    int ch(){
        if(pos==len){len=fread(buf,1,sizeof(buf),f);pos=0;if(!len)return -1;}
        return buf[pos++];
    }
    bool tok(string& s,size_t cap=1024){
        s.clear(); if(bad)return false; int c;
        do{c=ch();}while(c>=0 && c<=32);
        if(c<0)return false;
        do {if(s.size()>=cap){bad=true;return false;}s.push_back(char(c));c=ch();}while(c>=0 && c>32);
        return true;
    }
    bool integer(long long& x){
        string s;if(!tok(s,40))return false;
        size_t i=0;bool neg=false;if(s[0]=='-'||s[0]=='+'){neg=s[0]=='-';i++;}
        if(i==s.size())return false;
        unsigned long long v=0;
        for(;i<s.size();i++){if(s[i]<'0'||s[i]>'9')return false;unsigned d=s[i]-'0';if(v>(LLONG_MAX-d)/10)return false;v=v*10+d;}
        x=neg?-(long long)v:(long long)v;return true;
    }
    bool end(){string s;bool got=tok(s);return !got&&!bad;}
};
inline double minscore(double x,double a,double low){
    if(x==0)return 100;
    if(low<=60)return max(0.0,low);
    return min(100.0,60+log(a/x));
}
inline void answer(double p){if(!isfinite(p))p=0;printf("POINTS %.12f\n",clamp(p,0.0,100.0));}
