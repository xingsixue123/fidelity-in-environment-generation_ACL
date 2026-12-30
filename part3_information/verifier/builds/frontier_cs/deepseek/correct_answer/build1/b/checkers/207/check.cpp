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
    if (!in.nextLong(N64) || N64 < 1 || N64 > 200000) { printf("POINTS 0\n"); return 0; }
    int N = (int)N64;
    vector<int> S(N);
    for (int i = 0; i < N; i++) {
        long long v; if (!in.nextLong(v) || v < 0 || v >= N) { printf("POINTS 0\n"); return 0; }
        S[i] = (int)v;
    }
    if (!in.nextLong(M64) || M64 < 1 || M64 > 600000) { printf("POINTS 0\n"); return 0; }
    int M = (int)M64;
    vector<int> X(M), Y(M);
    for (int i = 0; i < M; i++) {
        long long a, b;
        if (!in.nextLong(a) || !in.nextLong(b) || a < 0 || a >= N || b < 0 || b >= N) { printf("POINTS 0\n"); return 0; }
        X[i] = (int)a; Y[i] = (int)b;
    }

    Scanner out(argv[2]);
    long long R;
    if (!out.nextLong(R) || R < 0 || R > M) { printf("POINTS 0\n"); return 0; }
    long long cost = 0;
    bool ok = true;
    vector<int> arr = S;
    for (long long k = 0; k < R; k++) {
        long long u, v;
        if (!out.nextLong(u) || !out.nextLong(v)) { ok = false; break; }
        if (u < 0 || u >= N || v < 0 || v >= N) { ok = false; break; }
        swap(arr[X[(size_t)k]], arr[Y[(size_t)k]]);
        swap(arr[(size_t)u], arr[(size_t)v]);
        long long d = u > v ? u - v : v - u;
        cost += d;
    }
    long long Vclaim;
    if (ok && !out.nextLong(Vclaim)) ok = false;
    if (ok && out.hasExtra()) ok = false;
    if (!ok) { printf("POINTS 0\n"); return 0; }

    long long V = (long long)R * cost;
    if (Vclaim != V) { printf("POINTS 0\n"); return 0; }
    for (int i = 0; i < N; i++) if (arr[i] != i) { ok = false; break; }
    if (!ok) { printf("POINTS 0\n"); return 0; }

    long long B = 0, H = 0;
    Scanner ref(argc >= 4 ? argv[3] : "/dev/null");
    if (!ref.nextLong(B) || !ref.nextLong(H)) { B = 0; H = 0; }
    if (H <= 0) {
        if (V == 0) { printf("POINTS 100.0000000000\n"); return 0; }
        printf("POINTS 0\n"); return 0;
    }
    if (B <= H) B = 2 * H;

    double P;
    if (V == 0) {
        P = 100.0;
    } else {
        long double Plow = 60.0L * max((long double)0.0, ((long double)B - (long double)V) / ((long double)B - (long double)H));
        if (Plow <= 60.0L) {
            P = (double)Plow;
        } else {
            long double r = (long double)H / (long double)V;
            P = (double)min((long double)100.0L, 60.0L + logl(r));
        }
    }
    if (P > 100.0) P = 100.0;
    if (P < 0.0) P = 0.0;
    printf("POINTS %.10f\n", P);
    return 0;
}
