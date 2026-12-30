// Checker for problem 213 (Sequence Shift).  usage: check <input> <contestant output> <reference(ignored)>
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

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    FILE* fi = fopen(argv[1], "r"); if (!fi) finish(0, "cannot open input");
    int n; if (fscanf(fi, "%d", &n) != 1 || n < 1) finish(0, "bad input");
    vector<int> a(n);
    for (int i = 0; i < n; i++) if (fscanf(fi, "%d", &a[i]) != 1) finish(0, "bad input");
    FILE* fo = fopen(argv[2], "rb"); if (!fo) finish(0, "cannot open output");
    Reader rd(fo);
    long long x, m;
    if (!rd.next(x)) finish(0, "missing/malformed x");
    if (!rd.next(m)) finish(0, "missing/malformed m");
    if (m < 0 || m > 230LL * n) finish(0, "m out of [0, 230n]");
    if (m > 0 && (x < 1 || x > n)) finish(0, "segment length x out of [1,n]");
    // x is irrelevant when there are no operations (documented in DECISIONS.md)
    for (long long i = 0; i < m; i++) {
        long long l, r, d;
        if (!rd.next(l) || !rd.next(r) || !rd.next(d)) finish(0, "missing/malformed operation " + to_string(i + 1));
        if (l < 1 || r > n || l > r || r - l + 1 != x) finish(0, "bad interval in operation " + to_string(i + 1));
        if (d != 0 && d != 1) finish(0, "bad direction in operation " + to_string(i + 1));
        int* p = a.data() + (l - 1);
        if (d == 0) rotate(p, p + 1, p + x);        // leftmost element goes to the right end
        else rotate(p, p + x - 1, p + x);           // rightmost element goes to the left end
    }
    if (!rd.eof()) finish(0, "trailing tokens after the last operation");
    if (rd.bad) finish(0, "malformed token");
    for (int i = 0; i < n; i++) if (a[i] != i + 1) finish(0, "sequence not sorted after the operations");
    double T = (double)m, N = n, P;
    if (m == 0) P = 100;
    else {
        double L = 60.0 * max(0.0, (230.0 * N - T) / (207.0 * N));
        if (L <= 60.0) P = L; else P = min(100.0, 60.0 + log(23.0 * N / T));
    }
    finish(P, "ok ops=" + to_string(m));
}
