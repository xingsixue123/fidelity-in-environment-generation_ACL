#pragma once
#include <bits/stdc++.h>
using namespace std;

struct Scan {
    string s;
    size_t p = 0;
    Scan(const char* name, size_t limit = 64'000'000) {
        ifstream f(name, ios::binary);
        if (!f) throw runtime_error("missing file");
        f.seekg(0, ios::end);
        auto n = f.tellg();
        if (n < 0 || (uint64_t)n > limit) throw runtime_error("file too large");
        s.resize((size_t)n);
        f.seekg(0);
        if (n && !f.read(s.data(), n)) throw runtime_error("file read");
    }
    void space() { while (p < s.size() && isspace((unsigned char)s[p])) ++p; }
    string_view token() {
        space();
        if (p == s.size()) throw runtime_error("missing token");
        size_t a = p;
        while (p < s.size() && !isspace((unsigned char)s[p])) ++p;
        return string_view(s.data()+a, p-a);
    }
    long long integer() {
        auto t = token(); long long v;
        auto z = from_chars(t.data(), t.data()+t.size(), v);
        if (z.ec != errc() || z.ptr != t.data()+t.size()) throw runtime_error("bad integer");
        return v;
    }
    double real() {
        auto t = token();
        if (t.size() > 100) throw runtime_error("bad real");
        string q(t); char *end;
        errno = 0; double v = strtod(q.c_str(), &end);
        if (end != q.c_str()+q.size() || !isfinite(v)) throw runtime_error("bad real");
        return v;
    }
    void end() { space(); if (p != s.size()) throw runtime_error("trailing data"); }
};
inline double clampScore(double v) { return isfinite(v) ? max(0.0, min(100.0, v)) : 0.0; }
inline double maxScore(double x, double a, double low) {
    return clampScore(low <= 60 ? low : 60 + log(x/a));
}
inline double minScore(double x, double a, double low) {
    return clampScore(low <= 60 ? low : 60 + log(a/x));
}
inline int report(double score) {
    cout << setprecision(15) << "POINTS " << clampScore(score) << '\n'; return 0;
}
