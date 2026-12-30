#pragma once
#include <bits/stdc++.h>
using namespace std;

struct Bad {};

struct Tokens {
    ifstream f;
    Tokens(const char *path, bool cap=true) : f(path, ios::binary) {
        if (!f) throw Bad{};
        if (cap && filesystem::file_size(path) > 32ULL*1024*1024) throw Bad{};
    }
    string next() {
        int c;
        do { c=f.get(); } while (c!=EOF && isspace((unsigned char)c));
        if (c==EOF) throw Bad{};
        string s;
        do {
            if (s.size()==256) throw Bad{};
            s.push_back((char)c);
            c=f.get();
        } while (c!=EOF && !isspace((unsigned char)c));
        return s;
    }
    void end() {
        int c;
        while ((c=f.get())!=EOF) if (!isspace((unsigned char)c)) throw Bad{};
    }
    long long integer() {
        string s=next();
        if (s.empty() || s[0]=='+' || (s.size()>1 && s[0]=='0') ||
            (s.size()>1 && s[0]=='-' && s[1]=='0') || s=="-") throw Bad{};
        size_t i=(s[0]=='-');
        __int128 v=0;
        for (;i<s.size();i++) {
            if (s[i]<'0' || s[i]>'9') throw Bad{};
            v=v*10+s[i]-'0';
            if (v>(__int128)LLONG_MAX+1) throw Bad{};
        }
        if (s[0]=='-') v=-v;
        if (v<LLONG_MIN || v>LLONG_MAX) throw Bad{};
        return (long long)v;
    }
    double real() {
        string s=next();
        size_t i=0, nd=0;
        if (i<s.size() && (s[i]=='+' || s[i]=='-')) i++;
        while (i<s.size() && isdigit((unsigned char)s[i])) i++,nd++;
        if (i<s.size() && s[i]=='.') {
            i++;
            while (i<s.size() && isdigit((unsigned char)s[i])) i++,nd++;
        }
        if (!nd) throw Bad{};
        if (i<s.size() && (s[i]=='e'||s[i]=='E')) {
            i++;
            if (i<s.size() && (s[i]=='+'||s[i]=='-')) i++;
            size_t start=i;
            while (i<s.size() && isdigit((unsigned char)s[i])) i++;
            if (i==start) throw Bad{};
        }
        if (i!=s.size()) throw Bad{};
        char *endp;
        double v=strtod(s.c_str(),&endp);
        if (*endp || !isfinite(v)) throw Bad{};
        return v;
    }
};

inline int input_int(const char *path) {
    ifstream f(path);
    int x;
    if (!(f>>x)) throw Bad{};
    return x;
}
inline void points(double x) {
    if (!isfinite(x)) x=0;
    cout<<fixed<<setprecision(10)<<"POINTS "<<clamp(x,0.0,100.0)<<'\n';
}
