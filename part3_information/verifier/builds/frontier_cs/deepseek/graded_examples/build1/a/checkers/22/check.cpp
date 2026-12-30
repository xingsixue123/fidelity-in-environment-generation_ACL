#include <bits/stdc++.h>
#include <fcntl.h>
#include <unistd.h>
using namespace std;

struct FastInput {
    static const int B = 1 << 20;
    int fd = -1;
    size_t pos = 0, len = 0;
    char buf[B];
    bool openFile(const char* name) {
        fd = ::open(name, O_RDONLY);
        return fd >= 0;
    }
    ~FastInput() { if (fd >= 0) ::close(fd); }
    int readChar() {
        if (pos == len) {
            ssize_t z = ::read(fd, buf, B);
            if (z <= 0) return -1;
            pos = 0; len = (size_t)z;
        }
        return (unsigned char)buf[pos++];
    }
    bool nextInt(long long &x) {
        int c = readChar();
        while (c >= 0 && c <= ' ') c = readChar();
        if (c < 0) return false;
        int sign = 1;
        if (c == '-' || c == '+') { if (c == '-') sign = -1; c = readChar(); }
        if (c < '0' || c > '9') return false;
        long long v = 0;
        while (c >= '0' && c <= '9') {
            v = v * 10 + (c - '0');
            if (v > (long long)4e18) return false;
            c = readChar();
        }
        x = sign * v;
        return true;
    }
    bool hasExtra() {
        int c = readChar();
        while (c >= 0 && c <= ' ') c = readChar();
        return c >= 0;
    }
};

struct DSU {
    vector<int> p, sz;
    DSU(int n) : p(n + 1), sz(n + 1, 1) { iota(p.begin(), p.end(), 0); }
    int find(int x) { while (p[x] != x) { p[x] = p[p[x]]; x = p[x]; } return x; }
    bool uni(int a, int b) {
        a = find(a); b = find(b);
        if (a == b) return false;
        if (sz[a] < sz[b]) swap(a, b);
        p[b] = a; sz[a] += sz[b]; return true;
    }
};

static inline unsigned long long pairKey(int a, int b) {
    if (a > b) swap(a, b);
    return ((unsigned long long)(unsigned)a << 32) | (unsigned)b;
}

int main(int argc, char** argv) {
    if (argc != 4) { puts("POINTS 0"); return 0; }
    FastInput fin;
    if (!fin.openFile(argv[1])) { puts("POINTS 0"); return 0; }
    long long nll;
    if (!fin.nextInt(nll) || nll < 1) { puts("POINTS 0"); return 0; }
    int N = (int)nll;
    vector<int> par(N + 1, 0), childCnt(N + 1, 0);
    unordered_set<unsigned long long> required;
    required.reserve((size_t)N * 2 + 16);
    for (int v = 2; v <= N; ++v) {
        long long p;
        if (!fin.nextInt(p) || p < 1 || p >= v) { puts("POINTS 0"); return 0; }
        par[v] = (int)p;
        childCnt[(int)p]++;
        required.insert(pairKey((int)p, v));
    }
    vector<int> leaves;
    for (int v = 1; v <= N; ++v) if (childCnt[v] == 0) leaves.push_back(v);
    sort(leaves.begin(), leaves.end());
    if (leaves.size() >= 2) {
        for (size_t i = 0; i < leaves.size(); ++i) {
            int a = leaves[i], b = leaves[(i + 1) % leaves.size()];
            required.insert(pairKey(a, b));
        }
    } else if (!leaves.empty()) {
        // Not expected under the statement's N >= 4 guarantees, but keep it well-defined.
        required.insert(pairKey(leaves[0], leaves[0]));
    }

    FastInput fo;
    if (!fo.openFile(argv[2])) { puts("POINTS 0"); return 0; }
    long long kll;
    if (!fo.nextInt(kll) || kll < 1 || kll > 4LL * N) { puts("POINTS 0"); return 0; }
    int K = (int)kll;
    vector<array<int, 4>> xs(K);
    vector<unsigned char> sz(K);
    vector<vector<int>> elems(N + 1);
    for (int i = 0; i < K; ++i) {
        long long sll;
        if (!fo.nextInt(sll) || sll < 0 || sll > 4) { puts("POINTS 0"); return 0; }
        int s = (int)sll;
        sz[i] = (unsigned char)s;
        for (int j = 0; j < s; ++j) {
            long long xll;
            if (!fo.nextInt(xll) || xll < 1 || xll > N) { puts("POINTS 0"); return 0; }
            int x = (int)xll;
            for (int t = 0; t < j; ++t) if (xs[i][t] == x) { puts("POINTS 0"); return 0; }
            xs[i][j] = x;
            elems[x].push_back(i);
        }
    }
    vector<int> head(K, -1), to(2 * (size_t)max(1, K - 1)), nxt(2 * (size_t)max(1, K - 1));
    int edgeCnt = 0;
    DSU dsu(K);
    int unions = 0;
    for (int i = 0; i + 1 < K; ++i) {
        long long a, b;
        if (!fo.nextInt(a) || !fo.nextInt(b) || a < 1 || a > K || b < 1 || b > K) {
            puts("POINTS 0"); return 0;
        }
        int u = (int)a - 1, v = (int)b - 1;
        to[edgeCnt] = v; nxt[edgeCnt] = head[u]; head[u] = edgeCnt++;
        to[edgeCnt] = u; nxt[edgeCnt] = head[v]; head[v] = edgeCnt++;
        if (dsu.uni(u, v)) ++unions;
    }
    if (fo.hasExtra()) { puts("POINTS 0"); return 0; }
    if (unions != K - 1) { puts("POINTS 0"); return 0; }

    unordered_set<unsigned long long> covered;
    covered.reserve(required.size() * 2 + 16);
    for (int i = 0; i < K; ++i) {
        int s = sz[i];
        for (int a = 0; a < s; ++a) {
            for (int b = a + 1; b < s; ++b) {
                unsigned long long key = pairKey(xs[i][a], xs[i][b]);
                if (required.find(key) != required.end()) covered.insert(key);
            }
        }
    }
    if (covered.size() != required.size()) { puts("POINTS 0"); return 0; }

    vector<int> present(K, 0), seen(K, 0), q(K);
    for (int v = 1; v <= N; ++v) {
        if (elems[v].empty()) { puts("POINTS 0"); return 0; }
        for (int u : elems[v]) present[u] = v;
        int qh = 0, qt = 0;
        q[qt++] = elems[v][0];
        seen[elems[v][0]] = v;
        while (qh < qt) {
            int u = q[qh++];
            for (int e = head[u]; e != -1; e = nxt[e]) {
                int w = to[e];
                if (present[w] == v && seen[w] != v) {
                    seen[w] = v;
                    q[qt++] = w;
                }
            }
        }
        if (qt != (int)elems[v].size()) { puts("POINTS 0"); return 0; }
    }

    double low = 60.0 * max(0.0, (5.0 * N - (double)K) / (2.0 * N));
    double score;
    if (low <= 60.0) score = max(0.0, low);
    else score = min(100.0, 60.0 + log((3.0 * N) / (double)K));
    cout << fixed << setprecision(10) << "POINTS " << score << "\n";
    return 0;
}
