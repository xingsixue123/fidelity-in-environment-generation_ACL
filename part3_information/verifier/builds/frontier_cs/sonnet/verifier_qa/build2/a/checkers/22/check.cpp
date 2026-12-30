// Checker for problem 22 (A+B Problem: width-3 tree decomposition of tree + outer ring).
// usage: check <input> <contestant output> <reference (unused)>
// Output: K; K lines "|X_i| elements"; K-1 lines "a b" (tree edges). Whitespace is free, extra
// non-whitespace output => invalid. Bags may be empty; repeated elements in a bag are deduplicated;
// more than 4 distinct elements => invalid.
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
    long long N;
    if (!in.nextInt(N)) { printf("bad input\nPOINTS 0\n"); return 0; }
    vector<int> par(N + 1, 0), deg(N + 1, 0);
    vector<pair<int, int>> edges;
    for (int i = 1; i < N; i++) {
        long long p; in.nextInt(p);
        par[i + 1] = (int)p;
        deg[p]++; deg[i + 1]++;
        edges.push_back({(int)p, i + 1});
    }
    vector<int> leaves;
    for (int v = 1; v <= N; v++) if (deg[v] == 1) leaves.push_back(v);
    int k = leaves.size();
    for (int i = 0; i < k; i++) edges.push_back({leaves[i], leaves[(i + 1) % k]});

    if (!out.load(argv[2], 1 << 26)) finish(0, "output unreadable or too large");
    long long K;
    if (!out.nextInt(K)) finish(0, "missing/invalid K");
    if (K < 1 || K > 4 * N) finish(0, "K out of range [1,4N]");
    vector<array<int, 4>> bag(K);
    vector<int> bsz(K, 0);
    for (long long i = 0; i < K; i++) {
        long long s;
        if (!out.nextInt(s)) finish(0, "missing/invalid bag size");
        if (s < 0) finish(0, "negative bag size");
        int c = 0;
        for (long long j = 0; j < s; j++) {
            long long e;
            if (!out.nextInt(e)) finish(0, "missing/invalid bag element");
            if (e < 1 || e > N) finish(0, "bag element out of range");
            bool dup = false;
            for (int t = 0; t < c; t++) if (bag[i][t] == (int)e) dup = true;
            if (dup) continue;
            if (c == 4) finish(0, "bag with more than 4 distinct elements");
            bag[i][c++] = (int)e;
        }
        bsz[i] = c;
    }
    // tree edges
    vector<int> uf(K);
    iota(uf.begin(), uf.end(), 0);
    function<int(int)> find = [&](int x) { while (uf[x] != x) { uf[x] = uf[uf[x]]; x = uf[x]; } return x; };
    vector<pair<int, int>> tedges;
    for (long long i = 0; i + 1 < K; i++) {
        long long a, b;
        if (!out.nextInt(a) || !out.nextInt(b)) finish(0, "missing/invalid tree edge");
        if (a < 1 || a > K || b < 1 || b > K) finish(0, "tree edge endpoint out of range");
        if (a == b) finish(0, "tree edge is a self-loop");
        int ra = find(a - 1), rb = find(b - 1);
        if (ra == rb) finish(0, "tree edges contain a cycle / duplicate");
        uf[ra] = rb;
        tedges.push_back({(int)a - 1, (int)b - 1});
    }
    if (!out.atEnd()) finish(0, "extra non-whitespace output after the complete answer");
    // coverage of every graph edge
    vector<unsigned long long> pairs;
    pairs.reserve(K * 6);
    for (long long i = 0; i < K; i++)
        for (int a = 0; a < bsz[i]; a++)
            for (int b = a + 1; b < bsz[i]; b++) {
                unsigned long long x = bag[i][a], y = bag[i][b];
                if (x > y) swap(x, y);
                pairs.push_back(x * 1000003ULL + y);
            }
    sort(pairs.begin(), pairs.end());
    pairs.erase(unique(pairs.begin(), pairs.end()), pairs.end());
    for (auto& e : edges) {
        unsigned long long x = e.first, y = e.second;
        if (x > y) swap(x, y);
        if (x == y) continue;
        if (!binary_search(pairs.begin(), pairs.end(), x * 1000003ULL + y)) finish(0, "a road is not covered by any bag");
    }
    // each vertex's bags must form a non-empty connected subtree
    vector<long long> cv(N + 1, 0), ce(N + 1, 0);
    for (long long i = 0; i < K; i++) for (int a = 0; a < bsz[i]; a++) cv[bag[i][a]]++;
    for (auto& te : tedges) {
        int u = te.first, v = te.second;
        for (int a = 0; a < bsz[u]; a++)
            for (int b = 0; b < bsz[v]; b++)
                if (bag[u][a] == bag[v][b]) ce[bag[u][a]]++;
    }
    for (int j = 1; j <= N; j++) {
        if (cv[j] == 0) finish(0, "a vertex appears in no bag");
        if (cv[j] - ce[j] != 1) finish(0, "bags of a vertex are not connected in the new tree");
    }
    double x = (double)K, a = 3.0 * N;
    double L = 60.0 * max(0.0, (5.0 * N - x) / (2.0 * N));
    double P;
    if (L <= 60.0) P = L; else P = min(100.0, 60.0 + log(a / x));
    char buf[100]; snprintf(buf, sizeof buf, "valid, K=%lld, N=%lld", K, N);
    finish(P, buf);
}
