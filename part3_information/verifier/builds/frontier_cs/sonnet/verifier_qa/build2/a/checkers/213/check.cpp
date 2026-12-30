// Checker for problem 213 (Sequence Shift).
// usage: check <input> <contestant output> <reference (unused)>
// Output: x ; m ; m lines "l r d" (r-l+1 = x, d=0 left shift, d=1 right shift). Whitespace is free,
// extra non-whitespace output => invalid.
#include <bits/stdc++.h>
using namespace std;

static void finish(double pts, const string& msg) {
    printf("%s\n", msg.c_str());
    if (pts < 0) pts = 0;
    if (pts > 100) pts = 100;
    printf("POINTS %.6f\n", pts);
    exit(0);
}

struct Tok {
    string buf; size_t p = 0;
    bool load(const char* fn, size_t cap) {
        FILE* f = fopen(fn, "rb");
        if (!f) return false;
        if (fseek(f, 0, SEEK_END) != 0) { fclose(f); return false; }
        long sz = ftell(f);
        if (sz < 0 || (size_t)sz > cap) { fclose(f); return false; }
        fseek(f, 0, SEEK_SET);
        buf.resize((size_t)sz);
        size_t got = sz > 0 ? fread(&buf[0], 1, (size_t)sz, f) : 0;
        fclose(f);
        buf.resize(got);
        return true;
    }
    static bool ws(char c) { return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f'; }
    void skipws() { while (p < buf.size() && ws(buf[p])) p++; }
    bool atEnd() { skipws(); return p >= buf.size(); }
    bool nextInt(long long& out) {
        skipws();
        if (p >= buf.size()) return false;
        size_t q = p; bool neg = false;
        if (buf[q] == '-') { neg = true; q++; }
        if (q >= buf.size() || !isdigit((unsigned char)buf[q])) return false;
        long long v = 0; int cnt = 0;
        while (q < buf.size() && isdigit((unsigned char)buf[q])) {
            v = v * 10 + (buf[q] - '0'); q++;
            if (++cnt > 17) return false;
        }
        if (q < buf.size() && !ws(buf[q])) return false;
        p = q; out = neg ? -v : v;
        return true;
    }
};

int main(int argc, char** argv) {
    if (argc < 3) { printf("usage\nPOINTS 0\n"); return 0; }
    Tok in, out;
    if (!in.load(argv[1], 1 << 26)) { printf("cannot read input\nPOINTS 0\n"); return 0; }
    long long n;
    if (!in.nextInt(n)) { printf("bad input\nPOINTS 0\n"); return 0; }
    vector<int> a(n);
    for (auto& v : a) { long long t; in.nextInt(t); v = (int)t; }
    if (!out.load(argv[2], 1 << 25)) finish(0, "output unreadable or too large");
    long long x, m;
    if (!out.nextInt(x)) finish(0, "missing/invalid x");
    if (x < 1 || x > n) finish(0, "segment length x out of range [1,n]");
    if (!out.nextInt(m)) finish(0, "missing/invalid m");
    if (m < 0 || m > 230 * n) finish(0, "m out of range [0,230n]");
    for (long long i = 0; i < m; i++) {
        long long l, r, d;
        if (!out.nextInt(l) || !out.nextInt(r) || !out.nextInt(d)) finish(0, "missing/invalid operation");
        if (l < 1 || r > n || l > r || r - l + 1 != x) finish(0, "illegal segment");
        if (d != 0 && d != 1) finish(0, "illegal direction");
        if (d == 0) rotate(a.begin() + (l - 1), a.begin() + l, a.begin() + r);          // leftmost goes to the right end
        else rotate(a.begin() + (l - 1), a.begin() + (r - 1), a.begin() + r);           // rightmost goes to the left end
    }
    if (!out.atEnd()) finish(0, "extra non-whitespace output after the complete answer");
    for (int i = 0; i < n; i++) if (a[i] != i + 1) finish(0, "sequence not sorted");
    double T = (double)m, nn = (double)n;
    double P;
    if (m == 0) P = 100;
    else {
        double L = 60.0 * max(0.0, (230 * nn - T) / (207 * nn));
        if (L <= 60.0) P = L; else P = min(100.0, 60.0 + log(23 * nn / T));
    }
    char buf[100]; snprintf(buf, sizeof buf, "valid, T=%lld", m);
    finish(P, buf);
}
