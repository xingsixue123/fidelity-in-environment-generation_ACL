// Checker for problem 22 (tree decomposition of tree + outer ring).  usage: check <input> <contestant output> <reference(ignored)>
#include <bits/stdc++.h>
using namespace std;

struct Reader {
    FILE* f; static const size_t BS = 1 << 16;
    unsigned char buf[BS]; size_t pos = 0, len = 0; bool bad = false;
    explicit Reader(FILE* ff) : f(ff) {}
    int peek() { if (pos == len) { len = f ? fread(buf, 1, BS, f) : 0; pos = 0; if (len == 0) return -1; } return buf[pos]; }
    void adv() { pos++; }
    static bool ws(int c) { return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f'; }
    void skipws() { for (;;) { int c = peek(); if (c != -1 && ws(c)) adv(); else return; } }
    bool eof() { skipws(); return peek() == -1; }
    bool next(long long& v) {
        skipws(); int c = peek(); if (c == -1) return false;
        bool neg = false; if (c == '-' || c == '+') { neg = (c == '-'); adv(); c = peek(); }
        if (c < '0' || c > '9') { bad = true; return false; }
        long long x = 0; int nd = 0;
        while (c >= '0' && c <= '9') { if (nd < 18) x = x * 10 + (c - '0'); nd++; adv(); c = peek(); }
        if (nd > 18) { bad = true; return false; }
        if (c != -1 && !ws(c)) { bad = true; return false; }
        v = neg ? -x : x; return true;
    }
};
static void finish(double p, const string& msg) {
    if (!(p >= 0)) p = 0;
    if (p > 100) p = 100;
    string m = msg; for (char& ch : m) if ((unsigned char)ch < 32 || (unsigned char)ch > 126) ch = '?';
    if (m.size() > 600) m.resize(600);
    printf("%s\nPOINTS %.6f\n", m.c_str(), p);
    exit(0);
}
struct DSU { vector<int> p; DSU(int n) : p(n) { iota(p.begin(), p.end(), 0); } int f(int x) { while (p[x] != x) { p[x] = p[p[x]]; x = p[x]; } return x; } bool u(int a, int b) { a = f(a); b = f(b); if (a == b) return false; p[a] = b; return true; } };

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    FILE* fi = fopen(argv[1], "r"); if (!fi) finish(0, "cannot open input");
    int N; if (fscanf(fi, "%d", &N) != 1 || N < 2) finish(0, "bad input");
    vector<int> par(N + 1, 0), deg(N + 1, 0);
    for (int i = 1; i < N; i++) { int p; if (fscanf(fi, "%d", &p) != 1) finish(0, "bad input"); par[i + 1] = p; deg[p]++; deg[i + 1]++; }
    // required edges
    vector<pair<int,int>> req;
    for (int i = 2; i <= N; i++) req.push_back({par[i], i});
    vector<int> leaves; for (int v = 1; v <= N; v++) if (deg[v] == 1) leaves.push_back(v);
    int kl = leaves.size();
    for (int i = 0; i < kl; i++) { int a = leaves[i], b = leaves[(i + 1) % kl]; if (a != b) req.push_back({a, b}); }

    FILE* fo = fopen(argv[2], "rb"); if (!fo) finish(0, "cannot open output");
    Reader rd(fo);
    long long K;
    if (!rd.next(K)) finish(0, "missing/malformed K");
    if (K < 1 || K > 4LL * N) finish(0, "K out of [1,4N]");
    vector<array<int,4>> bag(K); vector<unsigned char> sz(K, 0);
    vector<int> cntV(N + 1, 0), cntE(N + 1, 0);
    vector<unsigned long long> keys; keys.reserve(K * 6);
    for (long long i = 0; i < K; i++) {
        long long s; if (!rd.next(s)) finish(0, "missing/malformed bag size at bag " + to_string(i + 1));
        if (s < 0 || s > 4) finish(0, "bag size not in [0,4] at bag " + to_string(i + 1));
        sz[i] = (unsigned char)s;
        for (int j = 0; j < s; j++) {
            long long v; if (!rd.next(v)) finish(0, "missing/malformed element in bag " + to_string(i + 1));
            if (v < 1 || v > N) finish(0, "element out of [1,N] in bag " + to_string(i + 1));
            for (int t = 0; t < j; t++) if (bag[i][t] == v) finish(0, "duplicate element inside bag " + to_string(i + 1));
            bag[i][j] = (int)v;
        }
        for (int a = 0; a < s; a++) { cntV[bag[i][a]]++; for (int b = a + 1; b < s; b++) { int u = bag[i][a], v = bag[i][b]; if (u > v) swap(u, v); keys.push_back((unsigned long long)u * (N + 1) + v); } }
    }
    DSU dsu(K);
    for (long long i = 0; i + 1 < K; i++) {
        long long a, b; if (!rd.next(a) || !rd.next(b)) finish(0, "missing/malformed tree edge " + to_string(i + 1));
        if (a < 1 || a > K || b < 1 || b > K || a == b) finish(0, "bad tree edge endpoints");
        if (!dsu.u((int)a - 1, (int)b - 1)) finish(0, "tree edges contain a cycle / duplicate edge");
        const auto& A = bag[a - 1]; const auto& B = bag[b - 1];
        for (int x = 0; x < sz[a - 1]; x++) for (int y = 0; y < sz[b - 1]; y++) if (A[x] == B[y]) cntE[A[x]]++;
    }
    if (!rd.eof()) finish(0, "trailing tokens");
    if (rd.bad) finish(0, "malformed token");
    for (int v = 1; v <= N; v++) {
        if (cntV[v] == 0) finish(0, "vertex " + to_string(v) + " appears in no bag");
        if (cntE[v] != cntV[v] - 1) finish(0, "bags of vertex " + to_string(v) + " are not connected");
    }
    sort(keys.begin(), keys.end());
    for (auto& e : req) {
        int u = e.first, v = e.second; if (u > v) swap(u, v);
        unsigned long long key = (unsigned long long)u * (N + 1) + v;
        if (!binary_search(keys.begin(), keys.end(), key)) finish(0, "edge (" + to_string(u) + "," + to_string(v) + ") not covered by any bag");
    }
    double x = (double)K, n = N;
    double L = 60.0 * max(0.0, (5.0 * n - x) / (2.0 * n));
    double P = (L <= 60.0) ? L : min(100.0, 60.0 + log(3.0 * n / x));
    finish(P, "ok K=" + to_string(K) + " K/N=" + to_string(x / n));
}
