// Checker for 225 "merging sets": build sets by merging (g(A) < f(B)) so that q range-sets exist; fewer sets is better.
// usage: check <input> <output> <reference>   (reference unused)
#include <bits/stdc++.h>
using namespace std;
typedef unsigned long long u64;

static void finish(double pts, const string& msg) {
    if (!(pts >= 0)) pts = 0;
    if (pts > 100) pts = 100;
    printf("%s\nPOINTS %.6f\n", msg.c_str(), pts);
    exit(0);
}
static u64 splitmix(u64& x) {
    u64 z = (x += 0x9e3779b97f4a7c15ULL);
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
    return z ^ (z >> 31);
}

// buffered token reader
struct FileReader {
    FILE* f; vector<char> buf; size_t pos = 0, len = 0; bool eof = false;
    explicit FileReader(FILE* f_) : f(f_), buf(1 << 20) {}
    int get() {
        if (pos == len) {
            if (eof) return -1;
            len = fread(buf.data(), 1, buf.size(), f); pos = 0;
            if (len == 0) { eof = true; return -1; }
        }
        return (unsigned char)buf[pos++];
    }
    // 1 = ok, 0 = end of file, -1 = malformed
    int next(long long& v) {
        int c = get();
        while (c != -1 && isspace(c)) c = get();
        if (c == -1) return 0;
        bool neg = false;
        if (c == '-') { neg = true; c = get(); }
        else if (c == '+') c = get();
        if (c < '0' || c > '9') return -1;
        long long val = 0; int digits = 0;
        while (c >= '0' && c <= '9') {
            if (val < (long long)4e17) val = val * 10 + (c - '0');
            digits++;
            c = get();
        }
        if (c != -1 && !isspace(c)) return -1;
        v = neg ? -val : val;
        return 1;
    }
};

int main(int argc, char** argv) {
    if (argc < 3) { printf("POINTS 0\n"); return 0; }
    int n, q;
    vector<int> a;
    vector<pair<int, int>> qs;
    {
        FILE* f = fopen(argv[1], "rb");
        if (!f) finish(0, "cannot open input");
        FileReader r(f);
        long long v;
        if (r.next(v) != 1) finish(0, "bad input");
        n = (int)v;
        if (r.next(v) != 1) finish(0, "bad input");
        q = (int)v;
        a.resize(n + 1);
        for (int i = 1; i <= n; i++) { if (r.next(v) != 1) finish(0, "bad input"); a[i] = (int)v; }
        qs.resize(q);
        for (int i = 0; i < q; i++) {
            long long l, rr;
            if (r.next(l) != 1 || r.next(rr) != 1) finish(0, "bad input");
            qs[i] = {(int)l, (int)rr};
        }
        fclose(f);
    }
    // hashes of values
    vector<u64> H1(n + 1), H2(n + 1);
    u64 seed = 0x123456789abcdefULL;
    for (int v = 1; v <= n; v++) { H1[v] = splitmix(seed); H2[v] = splitmix(seed); }
    vector<u64> P1(n + 1, 0), P2(n + 1, 0);
    for (int i = 1; i <= n; i++) { P1[i] = P1[i - 1] + H1[a[i]]; P2[i] = P2[i - 1] + H2[a[i]]; }

    FILE* f = fopen(argv[2], "rb");
    if (!f) finish(0, "cannot open output");
    FileReader r(f);
    long long v;
    int st = r.next(v);
    if (st != 1) finish(0, st == 0 ? "empty output" : "malformed token");
    const long long LIM = 2200000;
    if (v < n || v > LIM) finish(0, "cnt_E out of range");
    int cntE = (int)v;
    vector<int> F(cntE + 1), G(cntE + 1), SZ(cntE + 1);
    vector<u64> A1(cntE + 1), A2(cntE + 1);
    for (int i = 1; i <= n; i++) { F[i] = G[i] = a[i]; SZ[i] = 1; A1[i] = H1[a[i]]; A2[i] = H2[a[i]]; }
    for (int i = n + 1; i <= cntE; i++) {
        long long u, w;
        int s1 = r.next(u);
        int s2 = s1 == 1 ? r.next(w) : s1;
        if (s1 != 1 || s2 != 1) finish(0, (s1 < 0 || s2 < 0) ? "malformed token" : "output ends early (operations)");
        if (u < 1 || w < 1 || u >= i || w >= i) finish(0, "operation " + to_string(i - n) + ": index out of range");
        if (!(G[u] < F[w])) finish(0, "operation " + to_string(i - n) + ": merge condition g(S_u) < f(S_v) violated");
        F[i] = F[u]; G[i] = G[w]; SZ[i] = SZ[u] + SZ[w]; A1[i] = A1[u] + A1[w]; A2[i] = A2[u] + A2[w];
    }
    for (int i = 0; i < q; i++) {
        long long k;
        int s = r.next(k);
        if (s != 1) finish(0, s == 0 ? "output ends early (answers)" : "malformed token");
        if (k < 1 || k > cntE) finish(0, "answer index out of range");
        int l = qs[i].first, rr = qs[i].second;
        if (SZ[k] != rr - l + 1 || A1[k] != P1[rr] - P1[l - 1] || A2[k] != P2[rr] - P2[l - 1])
            finish(0, "requirement " + to_string(i + 1) + " is not satisfied");
    }
    long long extra;
    if (r.next(extra) != 0) finish(0, "extra tokens at the end of the output");
    double x = cntE, Plow = 100.0 * (1.0 - x / 2200000.0), P;
    if (Plow <= 60.0) P = Plow;
    else P = min(100.0, 60.0 + log(880000.0 / x));
    char msg[100];
    snprintf(msg, sizeof msg, "cnt_E=%d", cntE);
    finish(P, msg);
}
