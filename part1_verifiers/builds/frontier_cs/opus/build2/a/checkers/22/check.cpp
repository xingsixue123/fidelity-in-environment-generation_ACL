// Checker for problem 22 (tree decomposition of width <= 3 of the tree + outer ring graph, K <= 4N bags).
#include "common.h"
#include <algorithm>
#include <numeric>
using namespace chk;

static int findp(std::vector<int>& par, int x) {
    while (par[x] != x) { par[x] = par[par[x]]; x = par[x]; }
    return x;
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <input> <output> [ref]");
    Reader in(argv[1]);
    long long N;
    if (!in.readInt(N, 2, 10000000)) finish(0, "bad input file");
    std::vector<std::pair<int, int>> edges;
    edges.reserve(2 * N);
    std::vector<int> deg(N + 1, 0);
    for (long long i = 2; i <= N; ++i) {
        long long p;
        if (!in.readInt(p, 1, i - 1)) finish(0, "bad input file");
        edges.push_back({(int)p, (int)i});
        deg[p]++; deg[i]++;
    }
    std::vector<int> leaves;
    for (long long v = 1; v <= N; ++v) if (deg[v] == 1) leaves.push_back((int)v);
    const size_t k = leaves.size();
    for (size_t i = 0; i < k; ++i) {
        int u = leaves[i], w = leaves[(i + 1) % k];
        if (u != w) edges.push_back({std::min(u, w), std::max(u, w)});
    }

    Reader out(argv[2]);
    long long K;
    if (!out.readLL(K)) fail("cannot read K");
    if (K < 1 || K > 4 * N) fail("K = " + std::to_string(K) + " is outside [1, 4N]");
    std::vector<int> bag((size_t)K * 4, 0);   // 0 = unused slot
    std::vector<unsigned char> bsz(K, 0);
    std::vector<int> occ(N + 1, 0);
    std::vector<uint64_t> pairs;
    pairs.reserve((size_t)K * 6);
    for (long long i = 0; i < K; ++i) {
        long long s;
        if (!out.readLL(s)) fail("cannot read the size of bag " + std::to_string(i + 1));
        if (s < 0 || s > 4) fail("bag " + std::to_string(i + 1) + " has size " + std::to_string(s) + " (must be at most 4)");
        int* b = &bag[(size_t)i * 4];
        for (long long j = 0; j < s; ++j) {
            long long x;
            if (!out.readLL(x)) fail("cannot read an element of bag " + std::to_string(i + 1));
            if (x < 1 || x > N) fail("bag " + std::to_string(i + 1) + " contains " + std::to_string(x) + " outside [1, N]");
            for (long long t = 0; t < j; ++t)
                if (b[t] == x) fail("bag " + std::to_string(i + 1) + " lists element " + std::to_string(x) + " twice");
            b[j] = (int)x;
        }
        bsz[i] = (unsigned char)s;
        for (long long j = 0; j < s; ++j) {
            occ[b[j]]++;
            for (long long t = j + 1; t < s; ++t) {
                uint64_t u = (uint64_t)std::min(b[j], b[t]), w = (uint64_t)std::max(b[j], b[t]);
                pairs.push_back(u * (uint64_t)(N + 1) + w);
            }
        }
    }
    // tree edges of the decomposition
    std::vector<int> par(K);
    std::iota(par.begin(), par.end(), 0);
    std::vector<int> conn(N + 1, 0);   // number of decomposition edges whose both ends contain j
    for (long long e = 0; e + 1 < K; ++e) {
        long long a, b;
        if (!out.readLL(a) || !out.readLL(b)) fail("cannot read edge " + std::to_string(e + 1) + " of the new tree");
        if (a < 1 || a > K || b < 1 || b > K || a == b) fail("edge " + std::to_string(e + 1) + " of the new tree is invalid");
        int ra = findp(par, (int)a - 1), rb = findp(par, (int)b - 1);
        if (ra == rb) fail("the new tree contains a cycle (edge " + std::to_string(e + 1) + ")");
        par[ra] = rb;
        const int* A = &bag[(size_t)(a - 1) * 4];
        const int* B = &bag[(size_t)(b - 1) * 4];
        for (int x = 0; x < bsz[a - 1]; ++x)
            for (int y = 0; y < bsz[b - 1]; ++y)
                if (A[x] == B[y]) conn[A[x]]++;
    }
    for (long long j = 1; j <= N; ++j) {
        if (occ[j] == 0) fail("vertex " + std::to_string(j) + " is in no bag");
        if (conn[j] != occ[j] - 1) fail("the bags containing vertex " + std::to_string(j) + " are not connected in the new tree");
    }
    std::sort(pairs.begin(), pairs.end());
    for (auto& e : edges) {
        uint64_t key = (uint64_t)e.first * (uint64_t)(N + 1) + (uint64_t)e.second;
        if (!std::binary_search(pairs.begin(), pairs.end(), key))
            fail("road (" + std::to_string(e.first) + "," + std::to_string(e.second) + ") is not contained in any bag");
    }
    double x = (double)K, Nd = (double)N;
    double L = 60.0 * std::max(0.0, (5.0 * Nd - x) / (2.0 * Nd));
    double pts = bandScore(L, 3.0 * Nd / x);
    finish(pts, "OK K=" + std::to_string(K) + " N=" + std::to_string(N));
}
