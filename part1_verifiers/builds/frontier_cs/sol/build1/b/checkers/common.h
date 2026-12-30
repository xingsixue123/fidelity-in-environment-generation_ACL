#pragma once
#include <bits/stdc++.h>
#include <charconv>
#include <filesystem>
using namespace std;

[[noreturn]] inline void reject() { cout << "POINTS 0\n"; exit(0); }
inline void award(double p) {
    if (!isfinite(p)) reject();
    cout << setprecision(15) << "POINTS " << clamp(p, 0.0, 100.0) << '\n';
}
struct Scan {
    string s;
    size_t p=0;
    Scan(const char* file, size_t cap=64*1024*1024) {
        error_code ec; auto z=filesystem::file_size(file,ec);
        if(ec || z>cap) reject();
        ifstream f(file,ios::binary); if(!f) reject();
        s.resize(z); f.read(s.data(),z); if(!f && !f.eof()) reject();
    }
    void ws(){ while(p<s.size() && isspace((unsigned char)s[p])) ++p; }
    bool next(string_view& v){
        ws(); if(p==s.size()) return false;
        size_t a=p; while(p<s.size() && !isspace((unsigned char)s[p])) ++p;
        v=string_view(s.data()+a,p-a); return true;
    }
    bool integer(long long& x){
        string_view v; if(!next(v) || v.size()>30) return false;
        if(v.size()>1 && v.front()=='+')v.remove_prefix(1);
        auto [q,e]=from_chars(v.data(),v.data()+v.size(),x);
        return e==errc() && q==v.data()+v.size();
    }
    long long integer(){long long x; if(!integer(x)) reject(); return x;}
    double real(){
        string_view v; if(!next(v) || v.size()>100) reject();
        char buf[101]; memcpy(buf,v.data(),v.size());buf[v.size()]=0;
        char* end; double x=strtod(buf,&end);
        if(end!=buf+v.size() || !isfinite(x)) reject();
        return x;
    }
    void finish(){ws();if(p!=s.size())reject();}
};
inline long long refint(const char* file) { Scan f(file,1024); auto x=f.integer(); f.finish(); return x; }
inline double refreal(const char* file) {Scan f(file,1024); auto x=f.real(); f.finish(); return x;}
