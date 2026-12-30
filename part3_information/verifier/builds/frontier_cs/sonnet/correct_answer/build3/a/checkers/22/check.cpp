// Checker for 22 "A+B Problem" (KOI): output a tree decomposition of width <= 3 with at most 4N bags.
#include "ck.h"

int main(int argc, char** argv) {
    if (argc < 3) fail("usage");
    string in, out;
    if (!readFile(argv[1], in, 1 << 26)) fail("cannot read input");
    if (!readFile(argv[2], out, 200u << 20)) fail("output unreadable or too large");
    Tok ti(in), to(out);
    long long N;
    if (!ti.nextInt(N) || N < 2) fail("bad input");
    vector<int> par(N + 1, 0), deg(N + 1, 0);
    // graph edges, stored as key = u*(N+1)+v with u<v
    vector<long long> keys;
    keys.reserve(2 * N);
    auto addEdge = [&](long long u, long long v) {
        if (u == v) return;
        if (u > v) swap(u, v);
        keys.push_back(u * (N + 1) + v);
    };
    for (long long i = 2; i <= N; i++) {
        long long p;
        if (!ti.nextInt(p) || p < 1 || p >= i) fail("bad input");
        par[i] = (int)p; deg[p]++; deg[i]++;
        addEdge(p, i);
    }
    vector<int> leaves;
    for (int v = 1; v <= N; v++) if (deg[v] == 1) leaves.push_back(v);
    for (size_t i = 0; i < leaves.size(); i++) addEdge(leaves[i], leaves[(i + 1) % leaves.size()]);
    sort(keys.begin(), keys.end());
    keys.erase(unique(keys.begin(), keys.end()), keys.end());
    vector<char> covered(keys.size(), 0);

    long long K;
    if (!to.nextInt(K)) fail("missing K");
    if (K < 1 || K > 4 * N) fail("K out of range [1,4N]");
    vector<array<int, 4>> bag(K);
    vector<unsigned char> bsz(K);
    vector<int> occ(N + 1, 0);
    for (long long i = 0; i < K; i++) {
        long long s;
        if (!to.nextInt(s) || s < 0 || s > 4) fail("bad bag size");
        bsz[i] = (unsigned char)s;
        for (int j = 0; j < s; j++) {
            long long v;
            if (!to.nextInt(v) || v < 1 || v > N) fail("bad bag element");
            for (int k = 0; k < j; k++) if (bag[i][k] == v) fail("duplicate element in bag");
            bag[i][j] = (int)v;
            occ[v]++;
        }
        // mark covered graph edges
        for (int a = 0; a < s; a++) for (int b = a + 1; b < s; b++) {
            long long u = bag[i][a], v = bag[i][b];
            if (u > v) swap(u, v);
            long long key = u * (N + 1) + v;
            auto it = lower_bound(keys.begin(), keys.end(), key);
            if (it != keys.end() && *it == key) covered[it - keys.begin()] = 1;
        }
    }
    for (size_t i = 0; i < keys.size(); i++) if (!covered[i]) fail("a road is not covered by any bag");
    for (int v = 1; v <= N; v++) if (!occ[v]) fail("vertex missing from all bags");
    // decomposition tree: K-1 edges, must form a spanning tree
    vector<int> dsu(K);
    iota(dsu.begin(), dsu.end(), 0);
    function<int(int)> find = [&](int x) { while (dsu[x] != x) { dsu[x] = dsu[dsu[x]]; x = dsu[x]; } return x; };
    vector<int> shared(N + 1, 0);
    for (long long i = 0; i + 1 < K; i++) {
        long long a, b;
        if (!to.nextInt(a) || !to.nextInt(b)) fail("truncated tree edges");
        if (a < 1 || a > K || b < 1 || b > K || a == b) fail("bad tree edge");
        int ra = find((int)a - 1), rb = find((int)b - 1);
        if (ra == rb) fail("tree edges contain a cycle");
        dsu[ra] = rb;
        for (int x = 0; x < bsz[a - 1]; x++)
            for (int y = 0; y < bsz[b - 1]; y++)
                if (bag[a - 1][x] == bag[b - 1][y]) shared[bag[a - 1][x]]++;
    }
    if (!to.atEnd()) fail("trailing garbage");
    // acyclic + K-1 edges => spanning tree. Subtree of bags containing v is connected iff #edges inside = #bags - 1.
    for (int v = 1; v <= N; v++) if (shared[v] != occ[v] - 1) fail("bags containing a vertex are not connected");
    double x = (double)K, n = (double)N, P;
    double L = 60.0 * max(0.0, (5.0 * n - x) / (2.0 * n));
    if (L <= 60.0) P = L;
    else P = min(100.0, 60.0 + log(3.0 * n / x));
    char msg[100]; snprintf(msg, sizeof msg, "ok K=%lld N=%lld", K, N);
    emit(P, msg);
}
