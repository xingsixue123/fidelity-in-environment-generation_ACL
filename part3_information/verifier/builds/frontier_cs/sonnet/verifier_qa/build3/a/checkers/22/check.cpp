// Checker for problem 22 (A+B Problem: tree decomposition with bags of size <= 4).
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


struct DSU {
    vector<int> p;
    explicit DSU(int n) : p(n) { iota(p.begin(), p.end(), 0); }
    int f(int x) { while (p[x] != x) { p[x] = p[p[x]]; x = p[x]; } return x; }
    bool u(int a, int b) { a = f(a); b = f(b); if (a == b) return false; p[a] = b; return true; }
};
int main(int argc, char** argv) {
    if (argc < 3) gradererr("usage");
    FILE* fi = fopen(argv[1], "rb");
    if (!fi) gradererr("cannot open input");
    Reader in(fi);
    long long N;
    if (!in.integer(N) || N < 2 || N > 2000000) gradererr("bad input N");
    vector<int> par(N + 1, 0), deg(N + 1, 0);
    for (int i = 2; i <= N; i++) {
        long long p;
        if (!in.integer(p) || p < 1 || p >= i) gradererr("bad input parent");
        par[i] = (int)p;
        deg[i]++; deg[p]++;
    }
    // required edges: tree edges + outer ring over the degree-1 vertices (increasing order)
    vector<unsigned long long> req;
    auto key = [](unsigned a, unsigned b) { if (a > b) swap(a, b); return ((unsigned long long)a << 32) | b; };
    for (int i = 2; i <= N; i++) req.push_back(key(par[i], i));
    vector<int> leaves;
    for (int v = 1; v <= N; v++) if (deg[v] == 1) leaves.push_back(v);
    int k = (int)leaves.size();
    if (k >= 2)
        for (int i = 0; i < k; i++) {
            int a = leaves[i], b = leaves[(i + 1) % k];
            if (a != b) req.push_back(key(a, b));
        }
    sort(req.begin(), req.end());
    req.erase(unique(req.begin(), req.end()), req.end());

    FILE* fo = fopen(argv[2], "rb");
    if (!fo) finish(0, "cannot open output");
    Reader out(fo);
    long long K;
    if (!out.integer(K)) finish(0, "invalid: cannot read K");
    if (K < 1 || K > 4 * N) finish(0, "invalid: K out of range [1,4N]");
    vector<int> bs(K + 1, 0);
    vector<int> el;  // distinct sorted elements of each bag
    el.reserve(K * 3);
    vector<int> occ(N + 1, 0);
    vector<unsigned long long> pairs;
    pairs.reserve(K * 4);
    for (long long i = 0; i < K; i++) {
        long long s;
        if (!out.integer(s)) finish(0, "invalid: bag header truncated or malformed");
        if (s < 0) finish(0, "invalid: negative bag size");
        int tmp[5];
        int c = 0;
        for (long long j = 0; j < s; j++) {
            long long v;
            if (!out.integer(v)) finish(0, "invalid: bag truncated or malformed");
            if (v < 1 || v > N) finish(0, "invalid: bag element out of range [1,N]");
            bool dup = false;
            for (int t = 0; t < c; t++) if (tmp[t] == v) dup = true;
            if (dup) continue;  // repeated elements are deduplicated
            if (c == 4) finish(0, "invalid: bag has more than 4 distinct elements");
            tmp[c++] = (int)v;
        }
        sort(tmp, tmp + c);
        for (int t = 0; t < c; t++) { el.push_back(tmp[t]); occ[tmp[t]]++; }
        bs[i + 1] = (int)el.size();
        for (int a = 0; a < c; a++)
            for (int b = a + 1; b < c; b++) pairs.push_back(key(tmp[a], tmp[b]));
    }
    DSU d((int)K);
    vector<int> cnt(N + 1, 0);
    for (long long i = 0; i + 1 < K; i++) {
        long long a, b;
        if (!out.integer(a) || !out.integer(b)) finish(0, "invalid: tree edge truncated or malformed");
        if (a < 1 || a > K || b < 1 || b > K || a == b) finish(0, "invalid: bad tree edge");
        if (!d.u((int)a - 1, (int)b - 1)) finish(0, "invalid: new tree has a cycle (or repeated edge)");
        // common elements of the two bags
        int ia = bs[a - 1], ea = bs[a], ib = bs[b - 1], eb = bs[b];
        while (ia < ea && ib < eb) {
            if (el[ia] == el[ib]) { cnt[el[ia]]++; ia++; ib++; }
            else if (el[ia] < el[ib]) ia++;
            else ib++;
        }
    }
    if (!out.cleanEnd()) finish(0, "invalid: extra non-whitespace output after the answer (or output too large)");
    for (int j = 1; j <= N; j++) {
        if (occ[j] == 0) finish(0, "invalid: a vertex appears in no bag");
        if (cnt[j] != occ[j] - 1) finish(0, "invalid: bags containing a vertex are not connected in the new tree");
    }
    sort(pairs.begin(), pairs.end());
    pairs.erase(unique(pairs.begin(), pairs.end()), pairs.end());
    for (auto e : req)
        if (!binary_search(pairs.begin(), pairs.end(), e)) finish(0, "invalid: a road is not covered by any bag");
    double Nn = (double)N, x = (double)K;
    double a = 3.0 * Nn;
    double L = 60.0 * max(0.0, (5.0 * Nn - x) / (2.0 * Nn));
    double P = (L <= 60.0) ? L : min(100.0, 60.0 + log(a / x));
    printf("N=%lld K=%lld\n", N, K);
    finish(P, "");
}
