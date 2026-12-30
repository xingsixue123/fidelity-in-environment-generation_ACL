// Problem 22: A+B Problem.  Tree decomposition (bags of size <= 4, K <= 4N bags) of "tree + outer ring on the leaves".
#include "common.h"
using namespace std;
#ifndef MAXBAG
#define MAXBAG 4  // maximum bag size from the statement (test builds may override)
#endif

static double run(int argc, char** argv) {
    if (argc < 3) fail("usage");
    Reader in(argv[1]);
    if (!in.ok()) fail("cannot open input");
    int N = (int)in.needLL("N");
    vector<int> par(N + 2, 0), deg(N + 2, 0);
    vector<pair<int,int>> edges;  // graph edges that must be covered
    for (int i = 1; i <= N - 1; i++) {
        int p = (int)in.needLL("p_i");
        par[i + 1] = p;
        deg[p]++;
        deg[i + 1]++;
        edges.push_back({p, i + 1});
    }
    vector<int> leaves;
    for (int v = 1; v <= N; v++)
        if (deg[v] == 1) leaves.push_back(v);
    int k = leaves.size();
    for (int i = 0; i < k; i++) {
        int u = leaves[i], v = leaves[(i + 1) % k];
        if (u != v) edges.push_back({u, v});
    }
    for (auto& e : edges)
        if (e.first > e.second) swap(e.first, e.second);
    sort(edges.begin(), edges.end());
    edges.erase(unique(edges.begin(), edges.end()), edges.end());

    Reader out(argv[2]);
    if (!out.ok()) fail("cannot open output");
    long long K = out.needLL("K");
    if (K < 1 || K > 4LL * N) fail("K out of range [1,4N]");
    vector<array<int, 8>> bag(K);
    vector<unsigned char> bsz(K);
    vector<int> cnt(N + 1, 0), ecnt(N + 1, 0);
    vector<char> covered(edges.size(), 0);
    auto findEdge = [&](int u, int v) -> long {
        auto it = lower_bound(edges.begin(), edges.end(), make_pair(u, v));
        if (it != edges.end() && *it == make_pair(u, v)) return it - edges.begin();
        return -1;
    };
    for (long long i = 0; i < K; i++) {
        long long sz = out.needLL("bag size");
        if (sz < 0 || sz > MAXBAG) fail("bag size out of range [0,4]");
        bsz[i] = (unsigned char)sz;
        for (int j = 0; j < sz; j++) {
            long long v = out.needLL("bag element");
            if (v < 1 || v > N) fail("bag element out of range");
            for (int t = 0; t < j; t++)
                if (bag[i][t] == v) fail("duplicate element inside a bag");
            bag[i][j] = (int)v;
            cnt[v]++;
        }
        for (int a = 0; a < sz; a++)
            for (int b = a + 1; b < sz; b++) {
                int u = min(bag[i][a], bag[i][b]), v = max(bag[i][a], bag[i][b]);
                long idx = findEdge(u, v);
                if (idx >= 0) covered[idx] = 1;
            }
    }
    // tree edges
    vector<int> dsu(K);
    iota(dsu.begin(), dsu.end(), 0);
    function<int(int)> find = [&](int x) {
        while (dsu[x] != x) {
            dsu[x] = dsu[dsu[x]];
            x = dsu[x];
        }
        return x;
    };
    for (long long i = 0; i < K - 1; i++) {
        long long a = out.needLL("tree edge endpoint"), b = out.needLL("tree edge endpoint");
        if (a < 1 || a > K || b < 1 || b > K) fail("tree edge endpoint out of range");
        if (a == b) fail("tree edge is a self loop");
        int ra = find((int)a - 1), rb = find((int)b - 1);
        if (ra == rb) fail("new tree contains a cycle / repeated edge");
        dsu[ra] = rb;
        // common elements
        for (int x = 0; x < bsz[a - 1]; x++)
            for (int y = 0; y < bsz[b - 1]; y++)
                if (bag[a - 1][x] == bag[b - 1][y]) ecnt[bag[a - 1][x]]++;
    }
    if (!out.atEOF()) fail("trailing garbage after the last edge");
    for (size_t i = 0; i < edges.size(); i++)
        if (!covered[i]) fail("edge (" + to_string(edges[i].first) + "," + to_string(edges[i].second) + ") is not covered by any bag");
    for (int v = 1; v <= N; v++) {
        if (cnt[v] == 0) fail("vertex " + to_string(v) + " appears in no bag");
        if (cnt[v] - ecnt[v] != 1) fail("bags containing vertex " + to_string(v) + " are not connected in the new tree");
    }
    double x = (double)K, Nn = N;
    double L = 60.0 * max(0.0, (5.0 * Nn - x) / (2.0 * Nn));
    if (L <= 60.0) return L;
    return upperBranch(3.0 * Nn, x);
}
int main(int argc, char** argv) { return guardedMain([&] { return run(argc, argv); }); }
