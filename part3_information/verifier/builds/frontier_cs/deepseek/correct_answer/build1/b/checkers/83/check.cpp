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
    long long n64;
    if (!in.nextLong(n64) || n64 < 1 || n64 > 2000000LL) { printf("POINTS 0\n"); return 0; }
    int n = (int)n64;
    Scanner out(argv[2]);
    vector<int> f(n + 1);
    bool ok = true;
    for (int i = 1; i <= n; i++) {
        long long v;
        if (!out.nextLong(v)) { ok = false; break; }
        if (v != 1 && v != -1) { ok = false; break; }
        f[i] = (int)v;
    }
    if (ok && out.hasExtra()) ok = false;
    if (!ok) { printf("POINTS 0\n"); return 0; }

    if (f[1] != 1) { printf("POINTS 0\n"); return 0; }

    vector<int> spf(n + 1);
    for (int i = 0; i <= n; i++) spf[i] = i;
    for (int i = 2; (long long)i * i <= n; i++) {
        if (spf[i] == i) {
            for (long long j = (long long)i * i; j <= n; j += i)
                if (spf[(int)j] == j) spf[(int)j] = i;
        }
    }
    for (int i = 2; i <= n; i++) {
        int p = spf[i];
        if (f[i] != f[p] * f[i / p]) { ok = false; break; }
    }
    if (!ok) { printf("POINTS 0\n"); return 0; }

    long long s = 0, M = 0;
    for (int i = 1; i <= n; i++) {
        s += f[i];
        long long a = s < 0 ? -s : s;
        if (a > M) M = a;
    }
    if (M < 1) { printf("POINTS 0\n"); return 0; }

    double R = 48.0;
    Scanner ref(argc >= 4 ? argv[3] : "/dev/null");
    double rd;
    if (ref.nextDouble(rd) && isfinite(rd) && rd > 0) R = rd;

    double x = (double)M;
    double L = 60.0 * R / x;
    double P;
    if (L <= 60.0) P = L;
    else { double r = R / x; P = 60.0 + log(r); }
    if (P > 100.0) P = 100.0;
    if (P < 0.0) P = 0.0;
    printf("POINTS %.10f\n", P);
    return 0;
}
