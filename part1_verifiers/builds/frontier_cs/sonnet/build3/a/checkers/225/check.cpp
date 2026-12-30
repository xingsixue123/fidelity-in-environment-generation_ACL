// Checker for problem 225 (merging sets with g(A) < f(B)).  usage: check <input> <contestant output> <reference(ignored)>
// Sets are tracked by (min, max, size, 64-bit sum of random per-value keys); the target set a[l..r] is compared the same way.
#include <bits/stdc++.h>
using namespace std;
#ifndef CNT_LIMIT
#define CNT_LIMIT 2200000LL
#endif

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
static unsigned long long sm(unsigned long long& s) { unsigned long long z = (s += 0x9e3779b97f4a7c15ULL); z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL; z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL; return z ^ (z >> 31); }

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    FILE* fi = fopen(argv[1], "r"); if (!fi) finish(0, "cannot open input");
    int n, q; if (fscanf(fi, "%d %d", &n, &q) != 2) finish(0, "bad input");
    vector<int> a(n + 1);
    for (int i = 1; i <= n; i++) if (fscanf(fi, "%d", &a[i]) != 1) finish(0, "bad input");
    vector<int> L(q), R(q);
    for (int i = 0; i < q; i++) if (fscanf(fi, "%d %d", &L[i], &R[i]) != 2) finish(0, "bad input");
    unsigned long long seed = 0x1234567ULL * 1000003ULL + (unsigned long long)n * 7919 + q;
    vector<unsigned long long> key(n + 1), pre(n + 1, 0);
    for (int v = 1; v <= n; v++) key[v] = sm(seed);
    for (int i = 1; i <= n; i++) pre[i] = pre[i - 1] + key[a[i]];

    FILE* fo = fopen(argv[2], "rb"); if (!fo) finish(0, "cannot open output");
    Reader rd(fo);
    long long cnt;
    if (!rd.next(cnt)) finish(0, "missing/malformed cnt_E");
    if (cnt < n || cnt > CNT_LIMIT) finish(0, "cnt_E out of [n, limit]");
    vector<unsigned short> mn(cnt + 1), mx(cnt + 1), sz(cnt + 1);
    vector<unsigned long long> hs(cnt + 1);
    for (int i = 1; i <= n; i++) { mn[i] = mx[i] = a[i]; sz[i] = 1; hs[i] = key[a[i]]; }
    for (long long c = n + 1; c <= cnt; c++) {
        long long u, v;
        if (!rd.next(u) || !rd.next(v)) finish(0, "missing/malformed merge line " + to_string(c - n));
        if (u < 1 || v < 1 || u >= c || v >= c) finish(0, "merge operand out of range at line " + to_string(c - n));
        if (!(mx[u] < mn[v])) finish(0, "g(S_u) < f(S_v) violated at line " + to_string(c - n));
        mn[c] = mn[u]; mx[c] = mx[v]; sz[c] = sz[u] + sz[v]; hs[c] = hs[u] + hs[v];
    }
    for (int i = 0; i < q; i++) {
        long long k; if (!rd.next(k)) finish(0, "missing/malformed requirement id " + to_string(i + 1));
        if (k < 1 || k > cnt) finish(0, "requirement id out of range");
        if (sz[k] != R[i] - L[i] + 1 || hs[k] != pre[R[i]] - pre[L[i] - 1]) finish(0, "set for requirement " + to_string(i + 1) + " is wrong");
    }
    if (!rd.eof()) finish(0, "trailing tokens");
    if (rd.bad) finish(0, "malformed token");
    double x = (double)cnt;
    double Pl = 100.0 * (1.0 - x / 2200000.0), P;
    if (Pl <= 60.0) P = max(0.0, Pl); else P = min(100.0, 60.0 + log(880000.0 / x));
    finish(P, "ok cnt_E=" + to_string(cnt));
}
