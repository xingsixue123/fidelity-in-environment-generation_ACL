#pragma once
#include <bits/stdc++.h>
using namespace std;

struct Scanner {
    string s;
    size_t p=0;
    bool ok=true;
    Scanner(const char* path, size_t cap=64*1024*1024) {
        ifstream f(path,ios::binary);
        if (!f) {ok=false; return;}
        f.seekg(0,ios::end);
        auto z=f.tellg();
        if(z<0 || (uint64_t)z>cap) {ok=false;return;}
        s.resize((size_t)z);
        f.seekg(0);
        if(!s.empty()) f.read(s.data(),s.size());
        if(!f && !s.empty()) ok=false;
    }
    void ws() {while(p<s.size() && isspace((unsigned char)s[p])) ++p;}
    bool token(string_view &v) {
        if(!ok) return false;
        ws(); if(p==s.size()) {ok=false;return false;}
        size_t a=p;
        while(p<s.size() && !isspace((unsigned char)s[p])) ++p;
        v=string_view(s.data()+a,p-a); return true;
    }
    bool integer(long long &v) {
        string_view t; if(!token(t)) return false;
        size_t i=0; bool neg=false;
        if(t[0]=='-') {neg=true;i=1;}
        if(i==t.size() || (t[i]=='0' && (neg || i+1<t.size()))) {ok=false;return false;}
        unsigned long long a=0, lim=neg?9223372036854775808ULL:9223372036854775807ULL;
        for(;i<t.size();++i) {
            unsigned char c=t[i]; if(c<'0'||c>'9') {ok=false;return false;}
            unsigned d=c-'0'; if(a>(lim-d)/10) {ok=false;return false;} a=a*10+d;
        }
        v=neg ? (a==9223372036854775808ULL?LLONG_MIN:-(long long)a):(long long)a;
        return true;
    }
    bool real(double &v) {
        string_view t; if(!token(t)) return false;
        size_t i=0;
        if(t[i]=='+'||t[i]=='-') ++i;
        size_t digits=0;
        while(i<t.size() && isdigit((unsigned char)t[i])) {++i;++digits;}
        if(i<t.size() && t[i]=='.') {++i;while(i<t.size()&&isdigit((unsigned char)t[i])) {++i;++digits;}}
        if(!digits) {ok=false;return false;}
        if(i<t.size() && (t[i]=='e'||t[i]=='E')) {
            ++i;if(i<t.size()&&(t[i]=='+'||t[i]=='-')) ++i;
            size_t e=i;while(i<t.size()&&isdigit((unsigned char)t[i])) ++i;
            if(i==e) {ok=false;return false;}
        }
        if(i!=t.size()) {ok=false;return false;}
        string tmp(t); char* end=nullptr;v=strtod(tmp.c_str(),&end);
        if(!isfinite(v)) {ok=false;return false;}
        return true;
    }
    bool end() {if(!ok)return false;ws();return p==s.size();}
};
inline long long rd(Scanner& sc) {long long x=0;sc.integer(x);return x;}
inline int case_no(const char* path) {
    string s(path);auto slash=s.find_last_of('/');auto dot=s.find_last_of('.');
    string t=s.substr(slash==string::npos?0:slash+1, dot==string::npos?string::npos:dot-(slash==string::npos?0:slash+1));
    if(t.empty()||t.size()>4||!all_of(t.begin(),t.end(),[](char c){return c>='0'&&c<='9';})) return -1;
    return stoi(t);
}
inline double max_score(double x,double r) {double y=60*x/r;return y<=60?max(0.0,y):min(100.0,60+log(x/r));}
inline double min_score(double x,double r) {if(x==0)return 100;double y=60*r/x;return y<=60?max(0.0,y):min(100.0,60+log(r/x));}
inline int finish(double points) {
    if(!isfinite(points)) points=0;
    points=max(0.0,min(100.0,points));
    cout<<fixed<<setprecision(10)<<"POINTS "<<points<<'\n';return 0;
}
