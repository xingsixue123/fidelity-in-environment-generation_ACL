#include <bits/stdc++.h>
using namespace std;

struct FastIn {
    FILE *f;
    unsigned char buf[1 << 16];
    size_t len = 0, pos = 0;
    bool eof = false;
    long long tokens = 0;
    FastIn(const char *path): f(fopen(path, "rb")) {}
    ~FastIn() { if (f) fclose(f); }
    bool ok() const { return f != nullptr; }
    int gc() {
        if (pos == len) {
            len = fread(buf, 1, sizeof(buf), f);
            pos = 0;
            if (len == 0) { eof = true; return -1; }
        }
        return buf[pos++];
    }
    bool readInt(long long &out) {
        int c = gc();
        while (c != -1 && isspace(c)) c = gc();
        if (c == -1) return false;
        bool neg = false;
        if (c == '-' || c == '+') { neg = (c == '-'); c = gc(); }
        if (c < '0' || c > '9') return false;
        long long x = 0;
        while (c >= '0' && c <= '9') {
            x = x * 10 + (c - '0');
            if (x > (long long)4e18) return false;
            c = gc();
        }
        out = neg ? -x : x;
        tokens++;
        return true;
    }
    bool more() {
        long long dummy;
        return readInt(dummy);
    }
};

static void print_points(double p) {
    p = max(0.0, min(100.0, p));
    cout << fixed << setprecision(6) << p << std::endl;
    cout.flush();
}

struct DSU {
    vector<int> p, r;
    DSU(int n): p(n), r(n, 0) { iota(p.begin(), p.end(), 0); }
    int find(int x) { return p[x] == x ? x : p[x] = find(p[x]); }
    bool unite(int a, int b) {
        a = find(a); b = find(b);
        if (a == b) return false;
        if (r[a] < r[b]) swap(a, b);
        p[b] = a;
        if (r[a] == r[b]) r[a]++;
        return true;
    }
};

int main(int argc, char **argv) {
    if (argc != 4) { print_points(0); return 0; }
    FastIn in(argv[1]), out(argv[2]);
    if (!in.ok() || !out.ok()) { print_points(0); return 0; }
    long long n;
    if (!in.readInt(n) || n < 4 || n > 100000) { print_points(0); return 0; }
    vector<int> par(n + 1, 0), deg(n + 1, 0);
    for (int i = 2; i <= n; i++) {
        long long p;
        if (!in.readInt(p) || p < 1 || p >= i) { print_points(0); return 0; }
        par[i] = p; deg[p]++; deg[i]++;
    }
    vector<int> leaves;
    for (int i = 1; i <= n; i++) if (deg[i] == 1) leaves.push_back(i);

    unordered_map<unsigned long long, int> edgeId;
    edgeId.reserve(4 * n);
    vector<pair<int,int>> edges;
    auto addEdge = [&](int u, int v) {
        if (u > v) swap(u, v);
        unsigned long long key = (unsigned long long)u * 2000000ULL + v;
        if (!edgeId.count(key)) {
            edgeId[key] = edges.size();
            edges.push_back({u, v});
        }
    };
    for (int i = 2; i <= n; i++) addEdge(par[i], i);
    for (size_t i = 0; i < leaves.size(); i++) addEdge(leaves[i], leaves[(i + 1) % leaves.size()]);

    long long K;
    if (!out.readInt(K) || K < 1 || K > 4 * n) { print_points(0); return 0; }
    vector<array<int,4>> sets(K);
    vector<int> setSize(K, 0);
    vector<vector<int>> occ(n + 1);
    vector<char> seenOrig(n + 1, 0);
    vector<char> covered(edges.size(), 0);
    for (int i = 0; i < K; i++) {
        long long sz;
        if (!out.readInt(sz) || sz < 0 || sz > 4) { print_points(0); return 0; }
        setSize[i] = sz;
        for (int j = 0; j < sz; j++) {
            long long v;
            if (!out.readInt(v) || v < 1 || v > n) { print_points(0); return 0; }
            sets[i][j] = v;
            occ[v].push_back(i);
            seenOrig[v] = 1;
        }
        for (int a = 0; a < sz; a++) for (int b = a + 1; b < sz; b++) {
            int u = sets[i][a], v = sets[i][b];
            if (u > v) swap(u, v);
            auto it = edgeId.find((unsigned long long)u * 2000000ULL + v);
            if (it != edgeId.end()) covered[it->second] = 1;
        }
    }
    for (int i = 1; i <= n; i++) if (!seenOrig[i]) { print_points(0); return 0; }
    for (bool x : covered) if (!x) { print_points(0); return 0; }

    vector<vector<int>> adj(K);
    vector<pair<int,int>> treeEdges(K - 1);
    for (int i = 0; i < K - 1; i++) {
        long long a, b;
        if (!out.readInt(a) || !out.readInt(b) || a < 1 || b < 1 || a > K || b > K || a == b) { print_points(0); return 0; }
        a--; b--;
        treeEdges[i] = {a, b};
        adj[a].push_back(b); adj[b].push_back(a);
    }
    if (out.more()) { print_points(0); return 0; }
    vector<char> vis(K, 0);
    queue<int> q; q.push(0); vis[0] = 1; int cnt = 1;
    while (!q.empty()) {
        int u = q.front(); q.pop();
        for (int v : adj[u]) if (!vis[v]) { vis[v] = 1; cnt++; q.push(v); }
    }
    if (cnt != K) { print_points(0); return 0; }

    long long totalOcc = 0;
    vector<int> start(n + 2, 0);
    for (int i = 1; i <= n; i++) { start[i] = totalOcc; totalOcc += occ[i].size(); }
    start[n + 1] = totalOcc;
    DSU dsu(totalOcc);
    for (auto [a, b] : treeEdges) {
        int i = 0, j = 0;
        while (i < setSize[a] && j < setSize[b]) {
            if (sets[a][i] == sets[b][j]) {
                int orig = sets[a][i];
                auto &v = occ[orig];
                int ia = lower_bound(v.begin(), v.end(), a) - v.begin();
                int ib = lower_bound(v.begin(), v.end(), b) - v.begin();
                dsu.unite(start[orig] + ia, start[orig] + ib);
                i++; j++;
            } else if (sets[a][i] < sets[b][j]) i++;
            else j++;
        }
    }
    for (int orig = 1; orig <= n; orig++) {
        if (occ[orig].size() < 2) continue;
        int base = start[orig];
        int root = dsu.find(base);
        for (size_t idx = 1; idx < occ[orig].size(); idx++) {
            if (dsu.find(base + idx) != root) { print_points(0); return 0; }
        }
    }

    double L = 60.0 * max(0.0, (5.0 * n - K) / (2.0 * n));
    double points;
    if (L <= 60.0) points = L;
    else points = min(100.0, 60.0 + log(3.0 * n / K));
    print_points(points);
    return 0;
}
