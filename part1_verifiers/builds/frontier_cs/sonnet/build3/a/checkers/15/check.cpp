// Checker for problem 15 (prefix/suffix block swap, lexicographically smallest permutation).
// usage: check <input> <contestant output> <reference(ignored)>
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
static vector<int> applyOp(const vector<int>& p, int x, int y) {
    int n = p.size(); vector<int> r; r.reserve(n);
    r.insert(r.end(), p.end() - y, p.end());
    r.insert(r.end(), p.begin() + x, p.end() - y);
    r.insert(r.end(), p.begin(), p.begin() + x);
    return r;
}
static unsigned long long enc(const vector<int>& p) { unsigned long long k = 0; for (int v : p) k = k * 16 + (v - 1); return k; }

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    FILE* fi = fopen(argv[1], "r"); if (!fi) finish(0, "cannot open input");
    int n; if (fscanf(fi, "%d", &n) != 1 || n < 1) finish(0, "bad input");
    vector<int> p(n);
    for (int i = 0; i < n; i++) if (fscanf(fi, "%d", &p[i]) != 1) finish(0, "bad input");

    // Target = lexicographically smallest permutation reachable within 4n operations.
    // For n <= 6 it is computed exactly by BFS (n = 3 is the only size where the identity is not always reachable; BFS over all
    // permutations for n = 4..9 showed that the identity is always reachable within the limit); for larger n the identity is assumed.
    vector<int> target(n); iota(target.begin(), target.end(), 1);
    if (n <= 6) {
        unordered_set<unsigned long long> seen; vector<vector<int>> cur{p}; seen.insert(enc(p));
        vector<int> best = p;
        vector<int> ident(n); iota(ident.begin(), ident.end(), 1);
        for (int d = 0; d < 4 * n && !cur.empty() && best != ident; d++) {   // the identity is the global minimum: stop once it is reached
            vector<vector<int>> nxt;
            for (auto& s : cur) for (int x = 1; x < n; x++) for (int y = 1; x + y < n; y++) {
                auto t = applyOp(s, x, y);
                if (seen.insert(enc(t)).second) { nxt.push_back(t); if (t < best) best = t; }
            }
            cur.swap(nxt);
        }
        target = best;
    }

    FILE* fo = fopen(argv[2], "rb"); if (!fo) finish(0, "cannot open output");
    Reader rd(fo);
    long long m;
    if (!rd.next(m)) finish(0, "missing/malformed m");
    if (m < 0 || m > 4LL * n) finish(0, "m out of [0,4n]");
    vector<int> cur = p;
    for (long long i = 0; i < m; i++) {
        long long x, y;
        if (!rd.next(x) || !rd.next(y)) finish(0, "missing/malformed operation " + to_string(i + 1));
        if (x < 1 || y < 1 || x + y >= n) finish(0, "invalid x,y in operation " + to_string(i + 1));
        cur = applyOp(cur, (int)x, (int)y);
    }
    if (!rd.eof()) finish(0, "trailing tokens");
    if (rd.bad) finish(0, "malformed token");
    if (cur != target) finish(0, "final permutation is not the lexicographically smallest reachable one");
    double N = n, x = (double)m, P;
    if (m == 0) P = 100;
    else {
        double L = 60.0 * max(0.0, (4.0 * N - x) / (2.0 * N - 1.0));
        P = (L <= 60.0) ? L : min(100.0, 60.0 + log((2.0 * N + 1.0) / x));
    }
    finish(P, "ok ops=" + to_string(m));
}
