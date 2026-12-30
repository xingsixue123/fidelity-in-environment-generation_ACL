#pragma once
#include <bits/stdc++.h>
using namespace std;

struct Reader {
    string s;
    size_t p=0;
    Reader(const char* path, size_t limit=100000000) {
        ifstream f(path, ios::binary);
        if (!f) throw runtime_error("file");
        f.seekg(0,ios::end);
        auto n=f.tellg();
        if(n<0 || (uint64_t)n>limit) throw runtime_error("size");
        s.resize((size_t)n); f.seekg(0);
        if(n && !f.read(s.data(),n)) throw runtime_error("read");
    }
    void ws(){while(p<s.size() && isspace((unsigned char)s[p])) ++p;}
    bool token(string &t){ws(); if(p==s.size())return false; size_t q=p; while(p<s.size()&&!isspace((unsigned char)s[p]))++p; t=s.substr(q,p-q);return true;}
    bool integer(long long &v){
        ws(); if(p==s.size())return false;
        size_t q=p; bool neg=false;
        if(s[p]=='-'||s[p]=='+')neg=s[p++]=='-';
        if(p==s.size()||!isdigit((unsigned char)s[p])){p=q;return false;}
        unsigned long long z=0,lim=neg?9223372036854775808ULL:9223372036854775807ULL;
        while(p<s.size()&&isdigit((unsigned char)s[p])){
            unsigned d=s[p++]-'0'; if(z>(lim-d)/10){p=q;return false;} z=z*10+d;
        }
        if(p<s.size()&&!isspace((unsigned char)s[p])){p=q;return false;}
        v=neg?(z==9223372036854775808ULL?LLONG_MIN:-(long long)z):(long long)z;return true;
    }
    bool num(int &v){long long a;if(!integer(a)||a<INT_MIN||a>INT_MAX)return false;v=(int)a;return true;}
    bool end(){ws();return p==s.size();}
};
inline double minimize(double x,double a,double low){if(x==0)return 100;return max(0.0,min(100.0,low<=60?low:60+log(a/x)));}
inline void points(double x){if(!isfinite(x))x=0;cout<<setprecision(15)<<"POINTS "<<clamp(x,0.0,100.0)<<'\n';}
