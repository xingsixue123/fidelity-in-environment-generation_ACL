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
    if (!in.nextLong(n64) || n64 < 1 || n64 > 10000000LL) { printf("POINTS 0\n"); return 0; }
    long long n = n64;

    long double sq = sqrtl((long double)n / 2.0L);
    long long req = (long long)floorl(sq + 1e-12L);
    if (req < 0) req = 0;

    Scanner out(argv[2]);
    long long m64;
    if (!out.nextLong(m64) || m64 < 0) { printf("POINTS 0\n"); return 0; }
    if (m64 < req) { printf("POINTS 0\n"); return 0; }
    long long m = m64;

    // Number of bits: 2^b > n.
    int b = 0;
    while ((1LL << b) <= n) b++;
    // Sidon bound: C(m,2) distinct nonzero XOR values in [1, 2^b-1].
    __int128 pairsN = (__int128)m * (m - 1) / 2;
    __int128 rangeN = ((__int128)1 << b) - 1;
    if (pairsN > rangeN) { printf("POINTS 0\n"); return 0; }
    if (m > 5000000) { printf("POINTS 0\n"); return 0; }

    vector<int> vals((size_t)m);
    vector<int> sorted;
    bool ok = true;
    for (long long i = 0; i < m; i++) {
        long long v;
        if (!out.nextLong(v)) { ok = false; break; }
        if (v < 1 || v > n) { ok = false; break; }
        vals[(size_t)i] = (int)v;
    }
    if (ok && out.hasExtra()) ok = false;
    if (!ok) { printf("POINTS 0\n"); return 0; }

    sorted = vals;
    sort(sorted.begin(), sorted.end());
    for (size_t i = 1; i < sorted.size(); i++) if (sorted[i] == sorted[i-1]) { ok = false; break; }
    if (!ok) { printf("POINTS 0\n"); return 0; }

    size_t range = (size_t)1 << b;
    vector<unsigned char> seen(range, 0);
    for (long long i = 0; i < m && ok; i++) {
        for (long long j = i + 1; j < m; j++) {
            int v = vals[(size_t)i] ^ vals[(size_t)j];
            if (seen[(size_t)v]) { ok = false; break; }
            seen[(size_t)v] = 1;
        }
    }
    if (!ok) { printf("POINTS 0\n"); return 0; }

    double R = (double)max<long long>(1, req);
    Scanner ref(argc >= 4 ? argv[3] : "/dev/null");
    double rd;
    if (ref.nextDouble(rd) && isfinite(rd) && rd > 0) R = rd;

    double X = (double)m;
    double L = 60.0 * X / R;
    double P;
    if (L <= 60.0) P = L;
    else { double r = X / R; P = 60.0 + log(r); }
    if (P > 100.0) P = 100.0;
    if (P < 0.0) P = 0.0;
    printf("POINTS %.10f\n", P);
    return 0;
}
