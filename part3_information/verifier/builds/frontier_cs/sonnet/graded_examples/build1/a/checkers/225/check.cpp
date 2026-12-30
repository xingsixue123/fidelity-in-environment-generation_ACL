// Checker for problem 225 (set merging).  usage: check <input> <output> <reference>
// Sets are verified with 128-bit additive random hashes (merged sets are always disjoint because g(A)<f(B)).
#include <bits/stdc++.h>
using namespace std;
typedef unsigned long long u64;

static void finish(double pts, const char* msg) {
    if (!(pts >= 0)) pts = 0;
    if (pts > 100) pts = 100;
    printf("%s\nPOINTS %.6f\n", msg, pts);
    exit(0);
}
static string slurp(const char* path, size_t cap) {
    string s;
    FILE* f = fopen(path, "rb");
    if (!f) return s;
    char buf[1 << 16];
    size_t n;
    while ((n = fread(buf, 1, sizeof buf, f)) > 0) {
        s.append(buf, n);
        if (s.size() > cap) break;
    }
    fclose(f);
    return s;
}
struct Tok {
    const string& s;
    size_t i = 0;
    explicit Tok(const string& str) : s(str) {}
    // 0 = EOF, 1 = ok, 2 = malformed
    int next(long long& v) {
        while (i < s.size() && isspace((unsigned char)s[i])) i++;
        if (i >= s.size()) return 0;
        size_t j = i;
        while (j < s.size() && !isspace((unsigned char)s[j])) j++;
        size_t k = i;
        bool neg = false;
        if (s[k] == '-' || s[k] == '+') { neg = s[k] == '-'; k++; }
        if (k == j || j - k > 17) { i = j; return 2; }
        long long r = 0;
        for (size_t q = k; q < j; q++) {
            if (!isdigit((unsigned char)s[q])) { i = j; return 2; }
            r = r * 10 + (s[q] - '0');
        }
        v = neg ? -r : r;
        i = j;
        return 1;
    }
};

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    string in = slurp(argv[1], 1 << 27);
    Tok ti(in);
    long long n, q;
    ti.next(n);
    ti.next(q);
    vector<int> a(n + 1);
    for (int i = 1; i <= n; i++) {
        long long v;
        ti.next(v);
        a[i] = (int)v;
    }
    vector<int> ql(q), qr(q);
    for (int i = 0; i < q; i++) {
        long long l, r;
        ti.next(l);
        ti.next(r);
        ql[i] = (int)l;
        qr[i] = (int)r;
    }
    mt19937_64 rng(0x5eed1234abcdULL);
    vector<u64> h1(n + 1), h2(n + 1);
    for (int v = 1; v <= n; v++) { h1[v] = rng(); h2[v] = rng(); }
    vector<u64> p1(n + 1, 0), p2(n + 1, 0);
    for (int i = 1; i <= n; i++) { p1[i] = p1[i - 1] + h1[a[i]]; p2[i] = p2[i - 1] + h2[a[i]]; }

    string out = slurp(argv[2], (size_t)80 << 20);
    Tok to(out);
    long long cntE;
    int st = to.next(cntE);
    if (st != 1) finish(0, "bad cnt_E");
    if (cntE < n || cntE > 2200000) finish(0, "cnt_E out of range");
    struct SetInfo { int mn, mx, sz; u64 x, y; };
    vector<SetInfo> S(cntE + 1);
    for (int i = 1; i <= n; i++) S[i] = {a[i], a[i], 1, h1[a[i]], h2[a[i]]};
    for (long long c = n + 1; c <= cntE; c++) {
        long long u, v;
        if (to.next(u) != 1 || to.next(v) != 1) finish(0, "bad merge line");
        if (u < 1 || v < 1 || u >= c || v >= c) finish(0, "merge index out of range");
        const SetInfo &A = S[u], &B = S[v];
        if (!(A.mx < B.mn)) finish(0, "merge condition g(A)<f(B) violated");
        S[c] = {A.mn, B.mx, A.sz + B.sz, A.x + B.x, A.y + B.y};
    }
    for (int i = 0; i < q; i++) {
        long long k;
        if (to.next(k) != 1) finish(0, "bad answer index");
        if (k < 1 || k > cntE) finish(0, "answer index out of range");
        const SetInfo& A = S[k];
        int l = ql[i], r = qr[i];
        if (A.sz != r - l + 1 || A.x != p1[r] - p1[l - 1] || A.y != p2[r] - p2[l - 1]) finish(0, "set does not match requirement");
    }
    long long extra;
    if (to.next(extra) != 0) finish(0, "trailing tokens");
    double x = (double)cntE, P;
    double L = 100.0 * (1.0 - x / 2200000.0);
    if (L <= 60.0) P = L;
    else P = min(100.0, 60.0 + log(880000.0 / x));
    fprintf(stderr, "n=%lld q=%lld cnt=%lld\n", n, q, cntE);
    finish(P, "ok");
}
