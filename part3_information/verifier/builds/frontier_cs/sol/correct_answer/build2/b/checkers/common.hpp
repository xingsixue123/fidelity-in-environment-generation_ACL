#pragma once
#include <bits/stdc++.h>
using namespace std;

struct Reader {
    ifstream f;
    bool valid;
    Reader(const char *path) : f(path), valid(bool(f)) {
        if (valid) {
            f.seekg(0, ios::end);
            auto n = f.tellg();
            if (n < 0 || n > 64LL * 1024 * 1024) valid = false;
            f.seekg(0);
        }
    }
    bool word(string &s) {
        if (!valid || !(f >> s)) return false;
        if (s.size() > 128) { valid = false; return false; }
        return true;
    }
    bool integer(long long &v) {
        string s; if (!word(s)) return false;
        const char *p=s.data(), *e=p+s.size();
        if (p<e && *p=='+') ++p;
        if (p==e) return false;
        auto z=from_chars(p,e,v);
        return z.ec==errc() && z.ptr==e;
    }
    bool real(double &v) {
        string s; if (!word(s)) return false;
        char *end=nullptr; errno=0;
        v=strtod(s.c_str(), &end);
        return end==s.c_str()+s.size() && end!=s.c_str() && isfinite(v);
    }
    bool done() { string s; return valid && !(f >> s); }
};
inline void points(double p) {
    if (!isfinite(p)) p=0;
    cout << fixed << setprecision(12) << "POINTS " << clamp(p,0.0,100.0) << '\n';
}
inline double maxscore(double x,double a,double low) {
    return low<=60 ? max(0.0,low) : min(100.0,60+log(x/a));
}
inline double minscore(double x,double a,double low) {
    if (x==0) return 100;
    return low<=60 ? max(0.0,low) : min(100.0,60+log(a/x));
}
