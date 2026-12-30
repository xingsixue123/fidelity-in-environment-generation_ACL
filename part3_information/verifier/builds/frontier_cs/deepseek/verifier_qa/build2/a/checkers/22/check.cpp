#include <bits/stdc++.h>
using namespace std;

struct Scanner {
    FILE* f; int c; bool bad = false;
    Scanner(FILE* f_) : f(f_), c(-2) {}
    int get() { if (c == -2) c = fgetc(f); int r = c; c = fgetc(f); return r; }
    bool nextInt(long long &v) {
        int ch; do { ch = get(); } while (ch != EOF && isspace(ch));
        if (ch == EOF) return false;
        int sgn = 1;
        if (ch == '-') { sgn = -1; ch = get(); }
        else if (ch == '+') ch = get();
        if (ch < '0' || ch > '9') return false;
        long long x = 0;
        int digits = 0;
        while (ch >= '0' && ch <= '9') {
            if (++digits > 18) return false;
            x = x * 10 + (ch - '0'); ch = get();
        }
        if (ch != EOF && !isspace(ch)) bad = true;
        v = sgn * x; return true;
    }
    bool allWhitespace() {
        if (bad) return false;
        while (c != EOF) { if (!isspace(c)) return false; c = fgetc(f); }
        return true;
    }
};

struct DSU {
    vector<int> par, sz;
    DSU(int n = 0) { init(n); }
    void init(int n) { par.resize(n); sz.assign(n, 1); iota(par.begin(), par.end(), 0); }
    int find(int x) { while (par[x] != x) { par[x] = par[par[x]]; x = par[x]; } return x; }
    bool unite(int a, int b) { a = find(a); b = find(b); if (a == b) return false; if (sz[a] < sz[b]) swap(a, b); par[b] = a; sz[a] += sz[b]; return true; }
};

int main(int argc, char** argv) {
    if (argc < 3) return 1;
    FILE* fi = fopen(argv[1], "rb"); FILE* fo = fopen(argv[2], "rb");
    if (!fi || !fo) { printf("POINTS 0\n"); return 0; }
    Scanner in(fi), out(fo);
    long long N;
    if (!in.nextInt(N) || N < 4 || N > 100000) { printf("POINTS 0\n"); return 0; }
    vector<int> deg(N + 1, 0);
    vector<pair<int,int>> treeEdges;
    treeEdges.reserve((size_t)N - 1);
    for (int i = 2; i <= N; ++i) {
        long long p;
        if (!in.nextInt(p) || p < 1 || p > i - 1) { printf("POINTS 0\n"); return 0; }
        treeEdges.push_back({(int)p, i});
        deg[p]++; deg[i]++;
    }
    vector<int> leaves;
    for (int i = 1; i <= N; ++i) if (deg[i] == 1) leaves.push_back(i);
    sort(leaves.begin(), leaves.end());

    auto enc = [&](int a, int b) -> long long { if (a > b) swap(a, b); return (long long)a * (N + 1) + b; };
    unordered_set<long long> required;
    required.reserve(treeEdges.size() * 2 + leaves.size() * 2 + 10);
    for (auto &e : treeEdges) required.insert(enc(e.first, e.second));
    int lc = (int)leaves.size();
    if (lc > 1) {
        for (int i = 0; i < lc; ++i) required.insert(enc(leaves[i], leaves[(i + 1) % lc]));
    }

    long long K;
    if (!out.nextInt(K) || K < 1 || K > 4 * N) { printf("POINTS 0\n"); return 0; }
    vector<array<int,4>> vals((size_t)K);
    vector<array<int,4>> occId((size_t)K);
    vector<int> valCnt((size_t)K, 0);
    vector<int> mark(N + 1, 0);
    int stamp = 0;
    vector<int> firstOcc(N + 1, -1);
    int totalOcc = 0;
    for (long long i = 0; i < K; ++i) {
        long long sz;
        if (!out.nextInt(sz)) { printf("POINTS 0\n"); return 0; }
        if (sz < 0 || sz > 64) { printf("POINTS 0\n"); return 0; }
        ++stamp;
        int cnt = 0;
        for (long long j = 0; j < sz; ++j) {
            long long v;
            if (!out.nextInt(v) || v < 1 || v > N) { printf("POINTS 0\n"); return 0; }
            int x = (int)v;
            if (mark[x] != stamp) {
                mark[x] = stamp;
                if (cnt >= 4) { printf("POINTS 0\n"); return 0; }
                vals[(size_t)i][cnt] = x;
                occId[(size_t)i][cnt] = totalOcc++;
                if (firstOcc[x] < 0) firstOcc[x] = occId[(size_t)i][cnt];
                ++cnt;
            }
        }
        valCnt[(size_t)i] = cnt;
    }
    vector<pair<int,int>> newEdges;
    newEdges.reserve((size_t)K - 1);
    DSU dsu(K);
    for (long long i = 0; i < K - 1; ++i) {
        long long a, b;
        if (!out.nextInt(a) || !out.nextInt(b) || a < 1 || b < 1 || a > K || b > K) { printf("POINTS 0\n"); return 0; }
        if (!dsu.unite((int)a - 1, (int)b - 1)) { printf("POINTS 0\n"); return 0; }
        newEdges.push_back({(int)a, (int)b});
    }
    if (!out.allWhitespace()) { printf("POINTS 0\n"); return 0; }

    for (int v = 1; v <= N; ++v) if (firstOcc[v] < 0) { printf("POINTS 0\n"); return 0; }

    DSU occDsu(totalOcc);
    for (auto &e : newEdges) {
        int u = e.first - 1, v = e.second - 1;
        for (int a = 0; a < valCnt[(size_t)u]; ++a) {
            for (int b = 0; b < valCnt[(size_t)v]; ++b) {
                if (vals[(size_t)u][a] == vals[(size_t)v][b]) {
                    occDsu.unite(occId[(size_t)u][a], occId[(size_t)v][b]);
                }
            }
        }
    }
    for (int i = 0; i < K; ++i) {
        for (int a = 0; a < valCnt[(size_t)i]; ++a) {
            int val = vals[(size_t)i][a];
            if (occDsu.find(occId[(size_t)i][a]) != occDsu.find(firstOcc[val])) { printf("POINTS 0\n"); return 0; }
        }
    }

    unordered_set<long long> covered;
    covered.reserve((size_t)K * 8 + 10);
    for (int i = 0; i < K; ++i) {
        int c = valCnt[(size_t)i];
        for (int a = 0; a < c; ++a) for (int b = a + 1; b < c; ++b) covered.insert(enc(vals[(size_t)i][a], vals[(size_t)i][b]));
    }
    for (long long key : required) if (!covered.count(key)) { printf("POINTS 0\n"); return 0; }

    double a = 3.0 * N;
    double L = 60.0 * max(0.0, (5.0 * N - (double)K) / (2.0 * N));
    double P;
    if (K == 0) P = 100.0;
    else if (L <= 60.0) P = L;
    else P = min(100.0, 60.0 + log(a / (double)K));
    if (!isfinite(P)) P = 0.0;
    P = max(0.0, min(100.0, P));
    printf("POINTS %.10f\n", P);
    return 0;
}
