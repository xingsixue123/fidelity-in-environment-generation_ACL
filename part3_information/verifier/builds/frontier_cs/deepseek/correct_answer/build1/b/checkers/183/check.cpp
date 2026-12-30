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
    long long N64, M64;
    if (!in.nextLong(N64) || !in.nextLong(M64)) { printf("POINTS 0\n"); return 0; }
    if (N64 < 1 || N64 > 100000 || M64 < 0 || M64 > 2000000LL) { printf("POINTS 0\n"); return 0; }
    int N = (int)N64, M = (int)M64;
    vector<pair<int,int>> edges;
    edges.reserve(M);
    bool ok = true;
    for (int i = 0; i < M; i++) {
        long long u, v;
        if (!in.nextLong(u) || !in.nextLong(v)) { ok = false; break; }
        if (u < 1 || u > N || v < 1 || v > N || u == v) { ok = false; break; }
        edges.emplace_back((int)(u-1), (int)(v-1));
    }
    if (!ok) { printf("POINTS 0\n"); return 0; }

    Scanner out(argv[2]);
    vector<int> sel(N);
    for (int i = 0; i < N; i++) {
        long long b;
        if (!out.nextLong(b)) { ok = false; break; }
        if (b != 0 && b != 1) { ok = false; break; }
        sel[i] = (int)b;
    }
    if (ok && out.hasExtra()) ok = false;
    if (!ok) { printf("POINTS 0\n"); return 0; }

    long long K = 0;
    for (int i = 0; i < N; i++) K += sel[i];
    for (auto& e : edges) {
        if (sel[e.first] && sel[e.second]) { ok = false; break; }
    }
    if (!ok) { printf("POINTS 0\n"); return 0; }

    double R = (double)max(1, N / 2);
    Scanner ref(argc >= 4 ? argv[3] : "/dev/null");
    double rd;
    if (ref.nextDouble(rd) && isfinite(rd) && rd > 0) R = rd;

    double x = (double)K;
    double L = 60.0 * x / R;
    double P;
    if (L <= 60.0) P = max(0.0, L);
    else { double r = x / R; P = 60.0 + log(r); }
    if (P > 100.0) P = 100.0;
    if (P < 0.0) P = 0.0;
    printf("POINTS %.10f\n", P);
    return 0;
}
