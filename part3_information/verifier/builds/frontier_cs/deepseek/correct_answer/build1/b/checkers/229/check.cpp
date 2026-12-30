#include <bits/stdc++.h>
using namespace std;

struct Scanner {
    FILE* f = nullptr;
    static const int BUF = 1 << 16;
    vector<char> buf;
    int idx = 0, sz = 0;
    Scanner(const char* path) { f = fopen(path, "rb"); buf.resize(BUF); }
    ~Scanner() { if (f) fclose(f); }
    int getChar() {
        if (!f) return -1;
        if (idx >= sz) { sz = (int)fread(buf.data(), 1, BUF, f); idx = 0; if (sz <= 0) return -1; }
        return (unsigned char)buf[idx++];
    }
    bool nextToken(string& s, int maxlen = 256) {
        s.clear(); int c;
        do { c = getChar(); if (c < 0) return false; } while (isspace(c));
        bool over = false;
        while (c >= 0 && !isspace(c)) { if ((int)s.size() < maxlen) s.push_back((char)c); else over = true; c = getChar(); }
        if (over) s.push_back('!');
        return true;
    }
    bool nextLong(long long& v) {
        string s; if (!nextToken(s, 80)) return false;
        errno = 0; char* e = nullptr; v = strtoll(s.c_str(), &e, 10);
        return !errno && e == s.c_str() + s.size() && !s.empty();
    }
    bool nextDouble(double& v) {
        string s; if (!nextToken(s, 256)) return false;
        errno = 0; char* e = nullptr; v = strtod(s.c_str(), &e);
        return !errno && e == s.c_str() + s.size() && !s.empty() && isfinite(v);
    }
    bool hasExtra() { string s; return nextToken(s, 256); }
};

int main(int argc, char** argv) {
    if (argc < 3) { printf("POINTS 0\n"); return 0; }
    Scanner in(argv[1]);
    long long n64, x;
    if (!in.nextLong(n64) || !in.nextLong(x)) { printf("POINTS 0\n"); return 0; }
    if (n64 < 1 || n64 > 200000 || x < 0 || x > 1000000000LL) { printf("POINTS 0\n"); return 0; }
    int n = (int)n64;
    vector<long long> t(n);
    for (int i = 0; i < n; i++) {
        long long v;
        if (!in.nextLong(v) || v < 1 || v > 1000000000LL) { printf("POINTS 0\n"); return 0; }
        t[i] = v;
    }

    Scanner out(argv[2]);
    long long claim;
    if (!out.nextLong(claim)) { printf("POINTS 0\n"); return 0; }
    vector<long long> diff(n + 1, 0);
    bool ok = true;
    for (int k = 0; k < 10; k++) {
        long long l, r, d;
        if (!out.nextLong(l) || !out.nextLong(r) || !out.nextLong(d)) { ok = false; break; }
        if (l < 1 || r < l || r > n || d < -x || d > x) { ok = false; break; }
        diff[(int)(l - 1)] += d;
        diff[(int)r] -= d;
    }
    if (ok && out.hasExtra()) ok = false;
    if (!ok) { printf("POINTS 0\n"); return 0; }

    vector<long long> tails;
    tails.reserve(n);
    long long add = 0;
    for (int i = 0; i < n; i++) {
        add += diff[i];
        long long v = t[i] + add;
        auto it = lower_bound(tails.begin(), tails.end(), v);
        if (it == tails.end()) tails.push_back(v);
        else *it = v;
    }
    long long len = (long long)tails.size();

    double P;
    double Plow = 100.0 * (double)len / (double)n;
    if (Plow <= 60.0) {
        P = max(0.0, Plow);
    } else {
        double a = 0.6 * (double)n;
        double r = (double)len / a;
        P = 60.0 + log(r);
    }
    if (P > 100.0) P = 100.0;
    if (P < 0.0) P = 0.0;
    printf("POINTS %.10f\n", P);
    return 0;
}
