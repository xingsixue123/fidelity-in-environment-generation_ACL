// Checker for problem 22 (tree decomposition of tree + outer leaf ring, bags <= 4, K <= 4N).
// usage: check <input> <output> <ref>
#include "ckcommon.h"
#include <algorithm>
#include <numeric>
#include <cstdint>
using namespace ck;

static std::vector<int> dsu;
static int findp(int x) { while (dsu[x] != x) { dsu[x] = dsu[dsu[x]]; x = dsu[x]; } return x; }

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check in out [ref]");
    Reader In(argv[1]);
    long long Nll;
    if (!read_ll(In, Nll) || Nll < 2) finish(0, "bad input");
    int N = (int)Nll;
    std::vector<int> par(N + 1, 0), deg(N + 1, 0);
    for (int i = 2; i <= N; i++) {
        long long p; if (!read_ll(In, p) || p < 1 || p >= i) finish(0, "bad input");
        par[i] = (int)p; deg[i]++; deg[p]++;
    }
    // roads: tree edges + outer ring over leaves (degree-1 vertices) in increasing order
    std::vector<std::pair<int,int>> roads;
    for (int i = 2; i <= N; i++) roads.push_back({par[i], i});
    std::vector<int> leaves;
    for (int v = 1; v <= N; v++) if (deg[v] == 1) leaves.push_back(v);
    int k = leaves.size();
    for (int i = 0; i < k && k >= 2; i++) {
        int u = leaves[i], w = leaves[(i + 1) % k];
        if (u != w) roads.push_back({std::min(u, w), std::max(u, w)});
    }

    Reader R(argv[2]);
    long long K;
    if (!read_ll(R, K)) reject("cannot read K");
    if (K < 1 || K > 4LL * N) reject("K out of range [1, 4N]");
    std::vector<int> bagStart(K + 2, 0), bagElems; bagElems.reserve(K * 4);
    std::vector<int> occ(N + 1, 0);
    std::vector<uint64_t> pairs; pairs.reserve(K * 6);
    for (long long b = 1; b <= K; b++) {
        long long s;
        if (!read_ll(R, s)) reject("cannot read size of set X_" + std::to_string(b));
        if (s < 0 || s > 4) reject("|X_" + std::to_string(b) + "| is not in [0, 4]");
        bagStart[b] = bagElems.size();
        for (long long t = 0; t < s; t++) {
            long long x;
            if (!read_ll(R, x)) reject("cannot read element of X_" + std::to_string(b));
            if (x < 1 || x > N) reject("element of X_" + std::to_string(b) + " out of range [1, N]");
            for (int u = bagStart[b]; u < (int)bagElems.size(); u++)
                if (bagElems[u] == x) reject("X_" + std::to_string(b) + " lists an element twice");
            bagElems.push_back((int)x);
            occ[x]++;
        }
        for (int u = bagStart[b]; u < (int)bagElems.size(); u++)
            for (int w = u + 1; w < (int)bagElems.size(); w++) {
                uint64_t a1 = std::min(bagElems[u], bagElems[w]), a2 = std::max(bagElems[u], bagElems[w]);
                pairs.push_back(a1 * (uint64_t)(N + 1) + a2);
            }
    }
    bagStart[K + 1] = bagElems.size();
    dsu.resize(K + 1); std::iota(dsu.begin(), dsu.end(), 0);
    std::vector<int> inner(N + 1, 0);  // number of tree edges whose both bags contain j
    for (long long e = 1; e <= K - 1; e++) {
        long long a, b;
        if (!read_ll(R, a) || !read_ll(R, b)) reject("cannot read edge " + std::to_string(e));
        if (a < 1 || a > K || b < 1 || b > K || a == b) reject("edge " + std::to_string(e) + " is invalid");
        int ra = findp((int)a), rb = findp((int)b);
        if (ra == rb) reject("edges do not form a tree (cycle or repeated edge)");
        dsu[ra] = rb;
        for (int u = bagStart[a]; u < bagStart[a + 1]; u++)
            for (int w = bagStart[b]; w < bagStart[b + 1]; w++)
                if (bagElems[u] == bagElems[w]) inner[bagElems[u]]++;
    }
    std::sort(pairs.begin(), pairs.end());
    pairs.erase(std::unique(pairs.begin(), pairs.end()), pairs.end());
    for (auto& rd : roads) {
        uint64_t key = (uint64_t)rd.first * (uint64_t)(N + 1) + rd.second;
        if (!std::binary_search(pairs.begin(), pairs.end(), key))
            reject("road (" + std::to_string(rd.first) + "," + std::to_string(rd.second) + ") is not contained in any set");
    }
    for (int j = 1; j <= N; j++) {
        if (occ[j] == 0) reject("S_" + std::to_string(j) + " is empty");
        if (inner[j] != occ[j] - 1) reject("S_" + std::to_string(j) + " is not connected in the new tree");
    }

    double x = (double)K, a = 3.0 * N;
    double L = 60.0 * std::max(0.0, (5.0 * N - x) / (2.0 * N));
    double P = log_band_min(L, a, x);
    printf("K=%lld N=%d reference=%.0f\n", K, N, a);
    finish(P);
}
