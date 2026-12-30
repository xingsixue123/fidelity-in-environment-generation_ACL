// Checker for problem 22 (tree decomposition of width <= 3 of a tree plus its outer ring of leaves).
#include "ckio.h"
#include <vector>
#include <algorithm>
#include <numeric>
#include <cstdint>

static int findp(std::vector<int>& par, int x) {
    while (par[x] != x) { par[x] = par[par[x]]; x = par[x]; }
    return x;
}

int main(int argc, char** argv) {
    if (argc < 3) fail("usage: check in out [ref]");
    Reader in(argv[1]);
    long long N;
    if (!in.read_int(N, 2, 10000000)) fail("bad input file");
    std::vector<int> deg(N + 1, 0);
    std::vector<std::pair<int, int>> need;  // edges that must be covered
    need.reserve(2 * N);
    for (long long i = 1; i < N; i++) {
        long long p;
        if (!in.read_int(p, 1, i)) fail("bad input file");
        need.push_back({(int)p, (int)i + 1});
        deg[p]++;
        deg[i + 1]++;
    }
    std::vector<int> leaves;
    for (int v = 1; v <= N; v++)
        if (deg[v] == 1) leaves.push_back(v);
    int k = (int)leaves.size();
    for (int i = 0; i < k; i++) {
        int u = leaves[i], v = leaves[(i + 1) % k];
        if (u != v) need.push_back({u, v});
    }

    Reader out(argv[2]);
    if (!out.ok()) fail("cannot open output");
    long long K;
    if (!out.read_int(K, 1, 4 * N)) fail("first token must be K in [1, 4N=%lld]", 4 * N);
    // bags stored as 4 slots (0 = empty)
    std::vector<int> bag(4 * K, 0);
    std::vector<unsigned char> bsz(K, 0);
    std::vector<int> cntBag(N + 1, 0), cntEdge(N + 1, 0);
    std::vector<uint64_t> pairs;
    pairs.reserve(6 * K);
    for (long long i = 0; i < K; i++) {
        long long s;
        if (!out.read_int(s, 0, 4)) fail("bag %lld: size must be an integer in [0, 4]", i + 1);
        bsz[i] = (unsigned char)s;
        for (int j = 0; j < s; j++) {
            long long v;
            if (!out.read_int(v, 1, N)) fail("bag %lld: element must be an integer in [1, N]", i + 1);
            for (int t = 0; t < j; t++)
                if (bag[4 * i + t] == v) fail("bag %lld: repeated element %lld", i + 1, v);
            bag[4 * i + j] = (int)v;
            cntBag[v]++;
        }
        for (int a = 0; a < s; a++)
            for (int b = a + 1; b < s; b++) {
                uint64_t u = bag[4 * i + a], v = bag[4 * i + b];
                if (u > v) std::swap(u, v);
                pairs.push_back(u << 32 | v);
            }
    }
    std::vector<int> par(K);
    std::iota(par.begin(), par.end(), 0);
    for (long long e = 0; e + 1 < K; e++) {
        long long a, b;
        if (!out.read_int(a, 1, K) || !out.read_int(b, 1, K)) fail("tree edge %lld: endpoints must be integers in [1, K]", e + 1);
        if (a == b) fail("tree edge %lld is a self-loop", e + 1);
        int ra = findp(par, (int)a - 1), rb = findp(par, (int)b - 1);
        if (ra == rb) fail("tree edges contain a cycle (edge %lld)", e + 1);
        par[ra] = rb;
        // count shared vertices between the two bags
        long long x = a - 1, y = b - 1;
        for (int i = 0; i < bsz[x]; i++)
            for (int j = 0; j < bsz[y]; j++)
                if (bag[4 * x + i] == bag[4 * y + j]) cntEdge[bag[4 * x + i]]++;
    }
    if (!out.at_eof()) fail("extra data after the K-1 tree edges");
    // K-1 acyclic edges on K vertices => tree.
    for (int v = 1; v <= N; v++) {
        if (cntBag[v] == 0) fail("vertex %d appears in no bag", v);
        // the bags containing v induce a forest; it is connected iff #edges == #bags - 1
        if (cntEdge[v] != cntBag[v] - 1) fail("bags containing vertex %d are not connected in the new tree", v);
    }
    std::sort(pairs.begin(), pairs.end());
    for (auto& e : need) {
        uint64_t u = e.first, v = e.second;
        if (u > v) std::swap(u, v);
        uint64_t key = u << 32 | v;
        if (!std::binary_search(pairs.begin(), pairs.end(), key))
            fail("road (%d, %d) is not contained in any bag", e.first, e.second);
    }
    double x = (double)K, n = (double)N;
    double low = 60.0 * std::max(0.0, (5.0 * n - x) / (2.0 * n));
    double pts = log_band(low, 3.0 * n / x);
    note("OK K=%lld reference=%.0f", K, 3.0 * n);
    finish(pts);
}
