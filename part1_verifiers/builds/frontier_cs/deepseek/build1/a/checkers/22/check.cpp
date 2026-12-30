#include <bits/stdc++.h>
using namespace std;

static void pts(long double p) {
    if (!isfinite((double)p)) p = 0;
    if (p < 0) p = 0;
    if (p > 100) p = 100;
    cout.setf(ios::fixed);
    cout << setprecision(10) << "POINTS " << (double)p << "\n";
}

static long long fileSize(const char* path) {
    ifstream f(path, ios::binary | ios::ate);
    if (!f) return -1;
    return (long long)f.tellg();
}

struct FastInput {
    static constexpr int BUF = 1 << 20;
    FILE* f = nullptr;
    char buf[BUF];
    int pos = 0, len = 0;
    explicit FastInput(const char* name) { f = fopen(name, "rb"); }
    ~FastInput() { if (f) fclose(f); }
    bool ok() const { return f != nullptr; }
    int get() {
        if (pos >= len) {
            len = (int)fread(buf, 1, BUF, f);
            pos = 0;
            if (len <= 0) return EOF;
        }
        return (unsigned char)buf[pos++];
    }
    bool readInt(long long &x) {
        int c = get();
        while (c != EOF && c <= ' ') c = get();
        if (c == EOF) return false;
        int sg = 1;
        if (c == '-') { sg = -1; c = get(); }
        if (c < '0' || c > '9') return false;
        long long v = 0;
        while (c >= '0' && c <= '9') {
            if (v < (1LL << 58)) v = v * 10 + (c - '0');
            c = get();
        }
        x = sg * v;
        return true;
    }
    bool hasMore() {
        int c = get();
        while (c != EOF && c <= ' ') c = get();
        return c != EOF;
    }
};

struct DSU {
    vector<int> p, sz;
    explicit DSU(int n = 0) : p(n + 1), sz(n + 1, 1) {
        iota(p.begin(), p.end(), 0);
    }
    int find(int x) { while (p[x] != x) { p[x] = p[p[x]]; x = p[x]; } return x; }
    bool unite(int a, int b) {
        a = find(a); b = find(b);
        if (a == b) return false;
        if (sz[a] < sz[b]) swap(a, b);
        p[b] = a; sz[a] += sz[b];
        return true;
    }
};

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    if (argc < 3) { pts(0); return 0; }
    if (fileSize(argv[2]) < 0 || fileSize(argv[2]) > 64'000'000) { pts(0); return 0; }
    FastInput in(argv[1]), out(argv[2]);
    if (!in.ok() || !out.ok()) { pts(0); return 0; }
    long long Nll;
    if (!in.readInt(Nll) || Nll < 1 || Nll > 100000) { pts(0); return 0; }
    int N = (int)Nll;
    vector<int> par(N + 1), deg(N + 1, 0);
    for (int i = 2; i <= N; ++i) {
        long long p;
        if (!in.readInt(p) || p < 1 || p > i - 1) { pts(0); return 0; }
        par[i] = (int)p;
        ++deg[i]; ++deg[par[i]];
    }

    auto keyOf = [&](int x, int y) -> long long {
        if (x > y) swap(x, y);
        return (long long)x * (N + 1) + y;
    };
    unordered_set<long long> req, covered;
    req.reserve((size_t)N * 3 + 10);
    covered.reserve((size_t)N * 6 + 10);
    for (int i = 2; i <= N; ++i) req.insert(keyOf(i, par[i]));
    vector<int> leaves;
    for (int i = 1; i <= N; ++i) if (deg[i] == 1) leaves.push_back(i);
    if ((int)leaves.size() >= 2) {
        for (size_t i = 0; i < leaves.size(); ++i) {
            req.insert(keyOf(leaves[i], leaves[(i + 1) % leaves.size()]));
        }
    }

    long long Kll;
    if (!out.readInt(Kll) || Kll < 1 || Kll > 4LL * N) { pts(0); return 0; }
    int K = (int)Kll;
    vector<vector<int>> X(K + 1);
    vector<int> vertCnt(N + 1, 0), internal(N + 1, 0);
    for (int i = 1; i <= K; ++i) {
        long long szll;
        if (!out.readInt(szll) || szll < 0 || szll > 4) { pts(0); return 0; }
        int sz = (int)szll;
        X[i].resize(sz);
        for (int j = 0; j < sz; ++j) {
            long long v;
            if (!out.readInt(v) || v < 1 || v > N) { pts(0); return 0; }
            X[i][j] = (int)v;
        }
        sort(X[i].begin(), X[i].end());
        if (unique(X[i].begin(), X[i].end()) != X[i].end()) { pts(0); return 0; }
        for (int v : X[i]) ++vertCnt[v];
        for (int a = 0; a < sz; ++a) for (int b = a + 1; b < sz; ++b) {
            long long k = keyOf(X[i][a], X[i][b]);
            if (req.count(k)) covered.insert(k);
        }
    }

    DSU dsu(K);
    for (int e = 1; e < K; ++e) {
        long long aa, bb;
        if (!out.readInt(aa) || !out.readInt(bb)) { pts(0); return 0; }
        if (aa < 1 || aa > K || bb < 1 || bb > K || aa == bb) { pts(0); return 0; }
        int a = (int)aa, b = (int)bb;
        if (!dsu.unite(a, b)) { pts(0); return 0; } // cycle or duplicate edge
        // Count common country labels on this new-tree edge.
        for (int u : X[a]) {
            if (binary_search(X[b].begin(), X[b].end(), u)) ++internal[u];
        }
    }
    if (out.hasMore()) { pts(0); return 0; }
    if ((int)covered.size() != (int)req.size()) { pts(0); return 0; }
    int root = dsu.find(1);
    for (int i = 2; i <= K; ++i) if (dsu.find(i) != root) { pts(0); return 0; }
    for (int j = 1; j <= N; ++j) {
        if (vertCnt[j] <= 0 || internal[j] != vertCnt[j] - 1) { pts(0); return 0; }
    }

    long double P;
    long double low = 60.0L * max((long double)0,
                                 ((long double)5 * N - K) / ((long double)2 * N));
    if (low <= 60.0L) {
        P = low;
    } else {
        long double r = 3.0L * N / (long double)K;
        P = min((long double)100, 60.0L + logl(r));
    }
    pts(P);
    return 0;
}
