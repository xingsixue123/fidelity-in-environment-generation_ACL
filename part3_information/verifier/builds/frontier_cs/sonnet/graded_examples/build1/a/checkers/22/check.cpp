// Checker for problem 22 (A+B Problem: tree decomposition of width <= 3 of tree + outer ring).
// usage: check <input> <output> <reference>
#include <bits/stdc++.h>
using namespace std;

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
    // returns false at EOF
    bool next(long long& v, bool& bad) {
        bad = false;
        while (i < s.size() && isspace((unsigned char)s[i])) i++;
        if (i >= s.size()) return false;
        size_t j = i;
        while (j < s.size() && !isspace((unsigned char)s[j])) j++;
        size_t len = j - i;
        size_t k = i;
        if (s[k] == '-' || s[k] == '+') k++;
        if (k == j || len > 18) bad = true;
        else
            for (size_t q = k; q < j; q++)
                if (!isdigit((unsigned char)s[q])) { bad = true; break; }
        if (!bad) v = atoll(s.substr(i, len).c_str());
        i = j;
        return true;
    }
};

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    string in = slurp(argv[1], 1 << 26);
    Tok ti(in);
    long long N;
    bool bad;
    ti.next(N, bad);
    vector<int> par(N + 1, 0), deg(N + 1, 0);
    for (int i = 2; i <= N; i++) {
        long long p;
        ti.next(p, bad);
        par[i] = (int)p;
        deg[i]++;
        deg[p]++;
    }
    // graph edges: tree edges + ring edges between leaves (tree degree 1) in increasing order
    vector<pair<int, int>> ge;
    for (int i = 2; i <= N; i++) ge.push_back({par[i], i});
    vector<int> leaves;
    for (int i = 1; i <= N; i++)
        if (deg[i] == 1) leaves.push_back(i);
    int k = leaves.size();
    for (int i = 0; i < k; i++) {
        int u = leaves[i], v = leaves[(i + 1) % k];
        if (u != v) ge.push_back({u, v});
    }

    string out = slurp(argv[2], (size_t)64 << 20);
    Tok to(out);
    long long K;
    if (!to.next(K, bad) || bad) finish(0, "bad K");
    if (K < 1 || K > 4 * N) finish(0, "K out of range");
    vector<array<int, 4>> bag(K);
    vector<int> bs(K, 0);
    vector<int> vcount(N + 1, 0);
    for (long long i = 0; i < K; i++) {
        long long s;
        if (!to.next(s, bad) || bad) finish(0, "bad bag size");
        if (s < 0 || s > 4) finish(0, "bag size out of range");
        bs[i] = (int)s;
        for (int j = 0; j < s; j++) {
            long long v;
            if (!to.next(v, bad) || bad) finish(0, "bad bag element");
            if (v < 1 || v > N) finish(0, "bag element out of range");
            for (int q = 0; q < j; q++)
                if (bag[i][q] == v) finish(0, "duplicate element in bag");
            bag[i][j] = (int)v;
            vcount[v]++;
        }
    }
    for (int v = 1; v <= N; v++)
        if (vcount[v] == 0) finish(0, "vertex not covered by any bag");
    // new tree edges
    vector<int> dsu(K);
    iota(dsu.begin(), dsu.end(), 0);
    function<int(int)> find = [&](int x) {
        while (dsu[x] != x) { dsu[x] = dsu[dsu[x]]; x = dsu[x]; }
        return x;
    };
    vector<int> ecount(N + 1, 0);
    for (long long e = 0; e + 1 < K; e++) {
        long long a, b;
        if (!to.next(a, bad) || bad) finish(0, "bad tree edge");
        if (!to.next(b, bad) || bad) finish(0, "bad tree edge");
        if (a < 1 || a > K || b < 1 || b > K || a == b) finish(0, "tree edge out of range");
        a--; b--;
        int ra = find(a), rb = find(b);
        if (ra == rb) finish(0, "new tree has a cycle");
        dsu[ra] = rb;
        for (int p = 0; p < bs[a]; p++)
            for (int q = 0; q < bs[b]; q++)
                if (bag[a][p] == bag[b][q]) ecount[bag[a][p]]++;
    }
    long long extra;
    if (to.next(extra, bad)) finish(0, "trailing tokens");
    // K-1 acyclic edges on K nodes => tree
    for (int v = 1; v <= N; v++)
        if (ecount[v] != vcount[v] - 1) finish(0, "bags of a vertex are not connected");
    // edge coverage
    unordered_set<unsigned long long> pairs;
    pairs.reserve((size_t)K * 6 * 2);
    for (long long i = 0; i < K; i++)
        for (int p = 0; p < bs[i]; p++)
            for (int q = p + 1; q < bs[i]; q++) {
                int a = min(bag[i][p], bag[i][q]), b = max(bag[i][p], bag[i][q]);
                pairs.insert((unsigned long long)a * 1000003ULL + b);
            }
    for (auto& e : ge) {
        int a = min(e.first, e.second), b = max(e.first, e.second);
        if (!pairs.count((unsigned long long)a * 1000003ULL + b)) finish(0, "graph edge not covered");
    }
    double x = (double)K, n = (double)N, P;
    double L = 60.0 * max(0.0, (5 * n - x) / (2 * n));
    if (L <= 60.0) P = L;
    else P = min(100.0, 60.0 + log(3 * n / x));
    fprintf(stderr, "N=%lld K=%lld leaves=%d\n", N, K, k);
    finish(P, "ok");
}
