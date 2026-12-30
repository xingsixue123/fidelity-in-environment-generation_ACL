// Checker for problem 225 (merging value-ordered sets to build range sets).
// usage: check <input> <contestant output> <reference (unused)>
#include <bits/stdc++.h>
using namespace std;
// ---------- streaming token reader (whitespace separated, bounded) ----------
struct Reader {
    FILE* f;
    unsigned char buf[1 << 16];
    size_t pos = 0, len = 0;
    unsigned long long total = 0;
    bool over = false;  // exceeded byte cap
    unsigned long long cap = 400ull << 20;  // max bytes consumed
    explicit Reader(FILE* ff) : f(ff) {}
    int get() {
        if (pos == len) {
            if (!f) return -1;
            len = fread(buf, 1, sizeof buf, f);
            pos = 0;
            if (len == 0) return -1;
            total += len;
            if (total > cap) { over = true; len = 0; return -1; }
        }
        return buf[pos++];
    }
    int peek() {
        int c = get();
        if (c >= 0) --pos;
        return c;
    }
    static bool isws(int c) { return c == ' ' || c == '\n' || c == '\t' || c == '\r' || c == '\v' || c == '\f'; }
    // reads next token (<= maxlen chars). returns false at EOF / too long / over
    bool token(string& t, size_t maxlen = 64) {
        t.clear();
        int c;
        while ((c = get()) >= 0 && isws(c)) {}
        if (c < 0) return false;
        while (c >= 0 && !isws(c)) {
            if (t.size() >= maxlen) return false;
            t.push_back((char)c);
            c = get();
        }
        return true;
    }
    bool integer(long long& v) {
        string t;
        if (!token(t, 24)) return false;
        size_t i = 0;
        bool neg = false;
        if (t[0] == '+' || t[0] == '-') { neg = t[0] == '-'; i = 1; }
        if (i >= t.size() || t.size() - i > 18) return false;
        long long r = 0;
        for (; i < t.size(); i++) {
            if (t[i] < '0' || t[i] > '9') return false;
            r = r * 10 + (t[i] - '0');
        }
        v = neg ? -r : r;
        return true;
    }
    // true iff only whitespace remains (and the cap was not hit)
    bool cleanEnd() {
        int c;
        while ((c = get()) >= 0 && isws(c)) {}
        return c < 0 && !over;
    }
};

static void finish(double pts, const char* why) {
    if (why && *why) printf("%s\n", why);
    if (pts < 0) pts = 0;
    if (pts > 100) pts = 100;
    printf("POINTS %.6f\n", pts);
    exit(0);
}
static void gradererr(const char* msg) {
    fprintf(stderr, "GRADER ERROR: %s\n", msg);
    printf("GRADER ERROR: %s\n", msg);
    exit(3);
}


static unsigned long long sm64(unsigned long long& s) {
    unsigned long long z = (s += 0x9e3779b97f4a7c15ULL);
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
    return z ^ (z >> 31);
}
int main(int argc, char** argv) {
    if (argc < 3) gradererr("usage");
    FILE* fi = fopen(argv[1], "rb");
    if (!fi) gradererr("cannot open input");
    Reader in(fi);
    long long n, q;
    if (!in.integer(n) || !in.integer(q) || n < 1 || n > 100000 || q < 1 || q > 1000000) gradererr("bad input n,q");
    vector<int> a(n + 1);
    for (int i = 1; i <= n; i++) { long long t; if (!in.integer(t) || t < 1 || t > n) gradererr("bad input perm"); a[i] = (int)t; }
    vector<int> ql(q), qr(q);
    for (int i = 0; i < q; i++) {
        long long l, r;
        if (!in.integer(l) || !in.integer(r) || l < 1 || r < l || r > n) gradererr("bad input query");
        ql[i] = (int)l; qr[i] = (int)r;
    }
    // random 128-bit signature per value; a set's signature is the sum over its (distinct) elements
    unsigned long long seed = 0x1234567887654321ULL;
    vector<unsigned long long> r1(n + 1), r2(n + 1);
    for (int v = 1; v <= n; v++) { r1[v] = sm64(seed); r2[v] = sm64(seed); }
    vector<unsigned long long> p1(n + 1, 0), p2(n + 1, 0);
    for (int i = 1; i <= n; i++) { p1[i] = p1[i - 1] + r1[a[i]]; p2[i] = p2[i - 1] + r2[a[i]]; }

    FILE* fo = fopen(argv[2], "rb");
    if (!fo) finish(0, "cannot open output");
    Reader out(fo);
    long long cntE;
    if (!out.integer(cntE)) finish(0, "invalid: cannot read cnt");
    if (cntE < n || cntE > 2200000) finish(0, "invalid: cnt out of range [n, 2.2e6]");
    vector<unsigned long long> h1(cntE + 1), h2(cntE + 1);
    vector<int> mn(cntE + 1), mx(cntE + 1), sz(cntE + 1);
    for (int i = 1; i <= n; i++) { h1[i] = r1[a[i]]; h2[i] = r2[a[i]]; mn[i] = mx[i] = a[i]; sz[i] = 1; }
    for (long long c = n + 1; c <= cntE; c++) {
        long long u, v;
        if (!out.integer(u) || !out.integer(v)) finish(0, "invalid: operation truncated or malformed");
        if (u < 1 || v < 1 || u >= c || v >= c) finish(0, "invalid: operand index out of range");
        if (!(mx[u] < mn[v])) finish(0, "invalid: merge violates g(S_u) < f(S_v)");
        h1[c] = h1[u] + h1[v]; h2[c] = h2[u] + h2[v];
        mn[c] = mn[u]; mx[c] = mx[v]; sz[c] = sz[u] + sz[v];
    }
    vector<int> ks(q);
    for (int i = 0; i < q; i++) {
        long long k;
        if (!out.integer(k)) finish(0, "invalid: answer list truncated or malformed");
        if (k < 1 || k > cntE) finish(0, "invalid: required-set index out of range");
        ks[i] = (int)k;
    }
    if (!out.cleanEnd()) finish(0, "invalid: extra non-whitespace output after the answer (or output too large)");
    for (int i = 0; i < q; i++) {
        int k = ks[i], l = ql[i], r = qr[i];
        if (sz[k] != r - l + 1 || h1[k] != p1[r] - p1[l - 1] || h2[k] != p2[r] - p2[l - 1]) {
            printf("requirement %d (l=%d r=%d) not satisfied\n", i + 1, l, r);
            finish(0, "invalid: a required set is wrong");
        }
    }
    double cnt = (double)cntE;
    double Plow = 100.0 * (1.0 - cnt / 2200000.0);
    double P = (Plow <= 60.0) ? Plow : min(100.0, 60.0 + log(880000.0 / cnt));
    printf("n=%lld q=%lld cnt=%lld\n", n, q, cntE);
    finish(P, "");
}
