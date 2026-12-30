#pragma once
#include <bits/stdc++.h>
using namespace std;

struct Tokens {
    string data;
    size_t p=0;
    bool good=true;
    Tokens(const char* path, size_t cap=64*1024*1024) {
        ifstream f(path,ios::binary);
        if(!f) {good=false;return;}
        f.seekg(0,ios::end); auto len=f.tellg();
        if(len<0 || (uint64_t)len>cap){good=false;return;}
        data.resize((size_t)len); f.seekg(0);
        if(len && !f.read(data.data(),len)) good=false;
    }
    bool word(string_view &v) {
        if(!good)return false;
        while(p<data.size() && isspace((unsigned char)data[p]))p++;
        if(p==data.size())return false;
        size_t s=p;
        while(p<data.size() && !isspace((unsigned char)data[p]))p++;
        v=string_view(data.data()+s,p-s);
        return true;
    }
    bool integer(long long &x) {
        string_view v;if(!word(v))return false;
        auto r=from_chars(v.data(),v.data()+v.size(),x);
        return r.ec==errc() && r.ptr==v.data()+v.size();
    }
    bool real(double &x) {
        string_view v;if(!word(v) || v.size()>100)return false;
        string s(v);char* end=nullptr; errno=0;x=strtod(s.c_str(),&end);
        return end==s.c_str()+s.size() && isfinite(x);
    }
    bool end() {string_view v;return good && !word(v);}
};
inline void points(double x){ if(!isfinite(x))x=0; printf("POINTS %.12f\n",max(0.0,min(100.0,x))); }
inline bool read_ref_number(const char* path,double &x){Tokens t(path,1024*1024);return t.real(x);}
