#pragma once
#include <bits/stdc++.h>
using namespace std;

// All official outputs are far below this bound. The cap also limits hostile files.
struct Tokens {
    ifstream in;
    bool ok;
    Tokens(const char *path): in(path, ios::binary), ok(false) {
        if (!in) return;
        in.seekg(0, ios::end);
        auto size = in.tellg();
        if (size < 0 || size > 64LL*1024*1024) return;
        in.seekg(0);
        ok=true;
    }
    bool get(string &s) {
        if (!ok) return false;
        s.clear();
        char c;
        while (in.get(c) && isspace((unsigned char)c)) {}
        if (!in) return false;
        do {
            if (s.size() >= 128) { ok=false; return false; }
            s.push_back(c);
        } while (in.get(c) && !isspace((unsigned char)c));
        return true;
    }
    bool integer(long long &v) {
        string s;
        if (!get(s)) return false;
        size_t i=0; bool neg=false;
        if (s[0]=='-') {neg=true;i=1;}
        if (i==s.size() || (s[i]=='0' && (i+1<s.size() || neg))) return false;
        unsigned long long z=0,lim=neg?9223372036854775808ULL:9223372036854775807ULL;
        for (;i<s.size();i++) {
            if (s[i]<'0'||s[i]>'9') return false;
            unsigned d=s[i]-'0';
            if (z>(lim-d)/10) return false;
            z=z*10+d;
        }
        v=neg ? (z==9223372036854775808ULL ? LLONG_MIN : -(long long)z) : (long long)z;
        return true;
    }
    bool real(double &v) {
        string s;
        if (!get(s)) return false;
        size_t i=0,n=s.size();
        if (s[i]=='+'||s[i]=='-') i++;
        bool digit=false;
        while (i<n && isdigit((unsigned char)s[i])) {digit=true;i++;}
        if (i<n && s[i]=='.') {
            i++;
            while (i<n && isdigit((unsigned char)s[i])) {digit=true;i++;}
        }
        if (!digit) return false;
        if (i<n && (s[i]=='e'||s[i]=='E')) {
            i++;
            if (i<n && (s[i]=='+'||s[i]=='-')) i++;
            size_t first=i;
            while (i<n && isdigit((unsigned char)s[i])) i++;
            if (i==first) return false;
        }
        if (i!=n) return false;
        char *end;
        v=strtod(s.c_str(),&end);
        return end==s.c_str()+s.size() && isfinite(v);
    }
    bool end() { string s; return ok && !get(s) && ok; }
};
inline void points(double p) {
    if (!isfinite(p)) p=0;
    p=max(0.,min(100.,p));
    cout<<fixed<<setprecision(10)<<"POINTS "<<p<<'\n';
}
inline int case_number(const char *p) {
    string s=p; size_t i=s.find_last_of('/'); s=s.substr(i==string::npos?0:i+1);
    return atoi(s.c_str());
}
