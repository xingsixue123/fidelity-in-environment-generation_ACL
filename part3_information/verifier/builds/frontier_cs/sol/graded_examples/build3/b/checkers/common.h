#pragma once
#include <bits/stdc++.h>
using namespace std;
struct Tokens {
    string data; size_t pos=0; bool ok=true;
    Tokens(const char* path, size_t cap=50000000) {
        ifstream f(path, ios::binary);
        if(!f) {ok=false; return;}
        f.seekg(0,ios::end); auto z=f.tellg();
        if(z<0 || (uint64_t)z>cap) {ok=false; return;}
        data.resize((size_t)z); f.seekg(0); f.read(data.data(),data.size());
        if(!f && !data.empty()) ok=false;
    }
    string_view next() {
        if(!ok) return {};
        while(pos<data.size() && isspace((unsigned char)data[pos])) ++pos;
        size_t st=pos;
        while(pos<data.size() && !isspace((unsigned char)data[pos])) ++pos;
        if(st==pos) {ok=false; return {};}
        return string_view(data.data()+st,pos-st);
    }
    bool end() {
        while(pos<data.size() && isspace((unsigned char)data[pos])) ++pos;
        return pos==data.size();
    }
    bool integer(long long &v) {
        auto s=next(); if(!ok || s.size()>25) return ok=false;
        auto r=from_chars(s.data(),s.data()+s.size(),v);
        return ok=(r.ec==errc() && r.ptr==s.data()+s.size());
    }
    bool real(double &v) {
        auto s=next(); if(!ok || s.size()>100) return ok=false;
        char buf[101]; memcpy(buf,s.data(),s.size()); buf[s.size()]=0;
        char *e; errno=0; v=strtod(buf,&e);
        return ok=(e==buf+s.size() && errno!=ERANGE && isfinite(v));
    }
};
inline void points(double p) { if(!isfinite(p)) p=0; printf("POINTS %.12f\n",clamp(p,0.0,100.0)); }
inline double maxscore(double x,double a,double low) {
    if(low<=60) return max(0.0,low);
    return min(100.0,60+log(x/a));
}
inline double minscore(double x,double a,double low) {
    if(x==0) return 100;
    if(low<=60) return max(0.0,low);
    return min(100.0,60+log(a/x));
}
