// Checker for 22 (A+B Problem: width-3 tree decomposition of a tree plus its leaf ring).
// usage: check <input> <contestant output> <reference (unused)>
#include "reader.h"
#include <vector>
#include <algorithm>
#include <cstdint>
#include <array>

static std::vector<int> dsu;
static int findp(int x) { while (dsu[x] != x) { dsu[x] = dsu[dsu[x]]; x = dsu[x]; } return x; }

int main(int argc, char** argv) {
    if (argc < 3) finishPoints(0, "usage error");
    TokReader in;
    if (!in.load(argv[1], 1u << 28)) finishPoints(0, "cannot read input");
    long long N;
    if (!in.readInt(N) || N < 2) finishPoints(0, "bad input");
    std::vector<std::pair<int, int>> gEdges;
    std::vector<int> deg(N + 1, 0);
    for (long long i = 2; i <= N; i++) {
        long long p; in.readInt(p);
        gEdges.push_back({(int)p, (int)i});
        deg[p]++; deg[i]++;
    }
    std::vector<int> leaves;
    for (int v = 1; v <= N; v++) if (deg[v] == 1) leaves.push_back(v);
    int k = leaves.size();
    for (int i = 0; i < k; i++) {
        int u = leaves[i], v = leaves[(i + 1) % k];
        if (u != v) gEdges.push_back({std::min(u, v), std::max(u, v)});
    }

    TokReader out;
    if (!out.load(argv[2], 100u << 20)) finishPoints(0, "cannot read output");
    if (out.tooBig) finishPoints(0, "output too large");
    long long K;
    if (!out.readInt(K, 1, 4 * N)) finishPoints(0, "K missing or not in [1, 4N]");
    std::vector<std::array<int, 4>> bag(K);
    std::vector<int> bsz(K);
    std::vector<int> cnt(N + 1, 0);
    std::vector<uint64_t> pairs;
    pairs.reserve(K * 3);
    char msg[256];
    for (long long i = 0; i < K; i++) {
        long long s;
        if (!out.readInt(s, 0, 4)) {
            std::snprintf(msg, sizeof msg, "bag %lld: size missing or not in [0,4]", i + 1);
            finishPoints(0, msg);
        }
        bsz[i] = (int)s;
        for (int j = 0; j < s; j++) {
            long long v;
            if (!out.readInt(v, 1, N)) {
                std::snprintf(msg, sizeof msg, "bag %lld: element missing or not in [1,N]", i + 1);
                finishPoints(0, msg);
            }
            for (int t = 0; t < j; t++) if (bag[i][t] == v) {
                std::snprintf(msg, sizeof msg, "bag %lld: duplicate element %lld", i + 1, v);
                finishPoints(0, msg);
            }
            bag[i][j] = (int)v;
            cnt[v]++;
        }
        for (int a = 0; a < s; a++) for (int b = a + 1; b < s; b++) {
            uint64_t u = bag[i][a], v = bag[i][b];
            if (u > v) std::swap(u, v);
            pairs.push_back(u * (uint64_t)(N + 1) + v);
        }
    }
    dsu.resize(K + 1);
    for (int i = 0; i <= K; i++) dsu[i] = i;
    std::vector<int> ecnt(N + 1, 0);
    for (long long e = 0; e + 1 < K; e++) {
        long long a, b;
        if (!out.readInt(a, 1, K) || !out.readInt(b, 1, K)) {
            std::snprintf(msg, sizeof msg, "tree edge %lld: missing or endpoint not in [1,K]", e + 1);
            finishPoints(0, msg);
        }
        if (a == b) { std::snprintf(msg, sizeof msg, "tree edge %lld: self loop", e + 1); finishPoints(0, msg); }
        int ra = findp(a), rb = findp(b);
        if (ra == rb) { std::snprintf(msg, sizeof msg, "tree edge %lld (%lld %lld) creates a cycle", e + 1, a, b); finishPoints(0, msg); }
        dsu[ra] = rb;
        // count shared elements
        for (int x = 0; x < bsz[a - 1]; x++)
            for (int y = 0; y < bsz[b - 1]; y++)
                if (bag[a - 1][x] == bag[b - 1][y]) ecnt[bag[a - 1][x]]++;
    }
    if (!out.eof()) finishPoints(0, "extra data after the tree edges");
    for (int j = 1; j <= N; j++) {
        if (cnt[j] == 0) { std::snprintf(msg, sizeof msg, "vertex %d appears in no bag", j); finishPoints(0, msg); }
        if (cnt[j] - ecnt[j] != 1) { std::snprintf(msg, sizeof msg, "bags containing vertex %d are not connected", j); finishPoints(0, msg); }
    }
    std::sort(pairs.begin(), pairs.end());
    for (auto& e : gEdges) {
        uint64_t u = e.first, v = e.second;
        if (u > v) std::swap(u, v);
        uint64_t key = u * (uint64_t)(N + 1) + v;
        if (!std::binary_search(pairs.begin(), pairs.end(), key)) {
            std::snprintf(msg, sizeof msg, "edge (%llu,%llu) is not contained in any bag", (unsigned long long)u, (unsigned long long)v);
            finishPoints(0, msg);
        }
    }
    double x = (double)K;
    double L = 60.0 * std::max(0.0, (5.0 * N - x) / (2.0 * N));
    double P = (L <= 60) ? L : std::min(100.0, 60.0 + std::log(3.0 * N / x));
    std::snprintf(msg, sizeof msg, "ok: N=%lld K=%lld", N, K);
    finishPoints(P, msg);
}
