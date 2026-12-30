// Checker for problem 22 (tree decomposition of width <= 3 for a tree + outer ring of leaves).
#include "common.h"
using namespace chk;

static int findp(std::vector<int> &par, int x) {
    while (par[x] != x) { par[x] = par[par[x]]; x = par[x]; }
    return x;
}

int main(int argc, char **argv) {
    if (argc < 3) finish(0, "usage: check <in> <out> [ref]");
    Reader in, out;
    if (!in.open(argv[1])) finish(0, "cannot open input");
    if (!out.open(argv[2])) fail("cannot open contestant output");
    long long N = readInt(in, 1, 10000000, "N");
    std::vector<int> par(N + 1, 0), deg(N + 1, 0);
    std::vector<std::pair<int,int>> gedges;
    gedges.reserve(2 * N);
    for (long long i = 2; i <= N; i++) {
        int p = (int)readInt(in, 1, i - 1, "p_i");
        gedges.push_back({p, (int)i});
        deg[p]++; deg[i]++;
    }
    std::vector<int> leaves;
    for (int v = 1; v <= N; v++) if (deg[v] == 1) leaves.push_back(v);
    int k = (int)leaves.size();
    for (int i = 0; i < k; i++) {
        int u = leaves[i], v = leaves[(i + 1) % k];
        if (u != v) gedges.push_back({std::min(u, v), std::max(u, v)});
    }

    long long K = readInt(out, 1, 4 * N, "K (1..4N)");
    std::vector<int> bagStart(K + 1, 0);
    std::vector<int> elems;
    elems.reserve(4 * K);
    std::vector<int> cntV(N + 1, 0);
    std::vector<unsigned long long> pairs;
    pairs.reserve(6 * K);
    for (long long i = 0; i < K; i++) {
        bagStart[i] = (int)elems.size();
        int s = (int)readInt(out, 0, 4, "|X_i| (0..4)");
        int b[4];
        for (int t = 0; t < s; t++) {
            b[t] = (int)readInt(out, 1, N, "element of X_i");
            for (int u = 0; u < t; u++)
                if (b[u] == b[t]) fail("bag " + std::to_string(i + 1) + " contains a repeated element");
            elems.push_back(b[t]);
            cntV[b[t]]++;
        }
        for (int t = 0; t < s; t++)
            for (int u = t + 1; u < s; u++) {
                unsigned long long x = std::min(b[t], b[u]), y = std::max(b[t], b[u]);
                pairs.push_back(x * (unsigned long long)(N + 1) + y);
            }
    }
    bagStart[K] = (int)elems.size();

    // tree edges of the decomposition
    std::vector<int> dsu(K + 1);
    for (int i = 0; i <= K; i++) dsu[i] = i;
    std::vector<int> cntE(N + 1, 0);
    for (long long e = 0; e + 1 < K; e++) {
        int a = (int)readInt(out, 1, K, "edge endpoint a");
        int b = (int)readInt(out, 1, K, "edge endpoint b");
        if (a == b) fail("self-loop edge in the new tree");
        int ra = findp(dsu, a), rb = findp(dsu, b);
        if (ra == rb) fail("edges of the new tree contain a cycle");
        dsu[ra] = rb;
        // count common elements
        for (int x = bagStart[a - 1]; x < bagStart[a]; x++)
            for (int y = bagStart[b - 1]; y < bagStart[b]; y++)
                if (elems[x] == elems[y]) cntE[elems[x]]++;
    }
    // K-1 edges without a cycle on K vertices => a spanning tree.

    for (int j = 1; j <= N; j++) {
        if (cntV[j] == 0) fail("vertex " + std::to_string(j) + " appears in no bag");
        if (cntE[j] != cntV[j] - 1) fail("bags containing vertex " + std::to_string(j) + " are not connected");
    }
    std::sort(pairs.begin(), pairs.end());
    for (auto &e : gedges) {
        unsigned long long key = (unsigned long long)e.first * (unsigned long long)(N + 1) + e.second;
        if (!std::binary_search(pairs.begin(), pairs.end(), key))
            fail("edge (" + std::to_string(e.first) + "," + std::to_string(e.second) + ") is not covered by any bag");
    }

    double x = (double)K;
    double L = 60.0 * std::max(0.0, (5.0 * N - x) / (2.0 * N));
    double P;
    if (L <= 60) P = L;
    else P = std::min(100.0, 60 + std::log(3.0 * N / x));
    finish(P, "OK K=" + std::to_string(K));
}
