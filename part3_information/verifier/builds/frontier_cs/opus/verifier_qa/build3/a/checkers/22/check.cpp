// Checker for problem 22 (A+B Problem: tree decomposition of a tree plus its outer leaf ring).
// usage: check <input> <contestant output> <reference (unused)>
#include <bits/stdc++.h>
#include "common.h"
using namespace chk;

static int find_root(std::vector<int>& par, int x) {
    while (par[x] != x) {
        par[x] = par[par[x]];
        x = par[x];
    }
    return x;
}

int main(int argc, char** argv) {
    if (argc < 3) grader_fail("usage: check <input> <output> [ref]");
    FILE* fi = fopen(argv[1], "r");
    if (!fi) grader_fail("cannot open input");
    int N;
    if (fscanf(fi, "%d", &N) != 1 || N < 2 || N > 10000000) grader_fail("bad input: N");
    std::vector<int> par(N + 1, 0), deg(N + 1, 0);
    std::vector<std::pair<int, int>> need;  // required edges (graph roads)
    for (int i = 2; i <= N; i++) {
        if (fscanf(fi, "%d", &par[i]) != 1 || par[i] < 1 || par[i] >= i) grader_fail("bad input: parent");
        deg[i]++;
        deg[par[i]]++;
        need.push_back({par[i], i});
    }
    fclose(fi);
    std::vector<int> leaves;
    for (int v = 1; v <= N; v++)
        if (deg[v] == 1) leaves.push_back(v);  // increasing order
    int k = (int)leaves.size();
    for (int i = 0; i < k; i++) {
        int a = leaves[i], b = leaves[(i + 1) % k];
        if (a != b) need.push_back({std::min(a, b), std::max(a, b)});
    }

    Reader r(argv[2]);
    if (!r.opened()) invalid("cannot open contestant output");
    long long K = need_int(r, "K", 1, 4LL * N);
    std::vector<std::array<int, 4>> bag(K + 1);
    std::vector<unsigned char> bsz(K + 1, 0);
    std::vector<uint64_t> pairs;
    pairs.reserve((size_t)K * 6);
    std::vector<int> cnt(N + 1, 0);
    for (long long i = 1; i <= K; i++) {
        long long s = need_int(r, "|X_i|", 0, (long long)4e18);
        int d = 0;
        for (long long t = 0; t < s; t++) {
            int e = (int)need_int(r, "element of X_i", 1, N);
            bool dup = false;
            for (int u = 0; u < d; u++)
                if (bag[i][u] == e) dup = true;
            if (dup) continue;
            if (d == 4) invalid("bag " + std::to_string(i) + " has more than 4 distinct elements");
            bag[i][d++] = e;
        }
        bsz[i] = (unsigned char)d;
        for (int u = 0; u < d; u++) {
            cnt[bag[i][u]]++;
            for (int w = u + 1; w < d; w++) {
                uint64_t a = (uint64_t)std::min(bag[i][u], bag[i][w]), b = (uint64_t)std::max(bag[i][u], bag[i][w]);
                pairs.push_back((a << 32) | b);
            }
        }
    }
    // tree edges
    std::vector<int> dsu(K + 1);
    std::iota(dsu.begin(), dsu.end(), 0);
    std::vector<int> ecnt(N + 1, 0);
    for (long long i = 0; i + 1 < K; i++) {
        long long a = need_int(r, "tree edge endpoint", 1, K);
        long long b = need_int(r, "tree edge endpoint", 1, K);
        if (a == b) invalid("tree edge " + std::to_string(i + 1) + " is a self-loop");
        int ra = find_root(dsu, (int)a), rb = find_root(dsu, (int)b);
        if (ra == rb) invalid("tree edges contain a cycle (edge " + std::to_string(i + 1) + ")");
        dsu[ra] = rb;
        for (int u = 0; u < bsz[a]; u++)
            for (int w = 0; w < bsz[b]; w++)
                if (bag[a][u] == bag[b][w]) ecnt[bag[a][u]]++;
    }
    need_eof(r);

    // every vertex: non-empty, connected occurrence set (forest => connected iff edges = nodes - 1)
    for (int j = 1; j <= N; j++) {
        if (cnt[j] == 0) invalid("vertex " + std::to_string(j) + " is in no bag");
        if (ecnt[j] != cnt[j] - 1) invalid("bags containing vertex " + std::to_string(j) + " are not connected");
    }
    // every road is covered
    std::sort(pairs.begin(), pairs.end());
    for (auto& e : need) {
        uint64_t key = ((uint64_t)e.first << 32) | (uint64_t)e.second;
        if (!std::binary_search(pairs.begin(), pairs.end(), key))
            invalid("road (" + std::to_string(e.first) + "," + std::to_string(e.second) + ") is not covered by any bag");
    }
    double x = (double)K;
    double L = 60.0 * std::max(0.0, (5.0 * N - x) / (2.0 * N));
    double pts = (L <= 60.0) ? L : log_band(3.0 * N / x);
    char msg[200];
    snprintf(msg, sizeof msg, "OK: K=%lld N=%d (reference 3N=%d)", K, N, 3 * N);
    finish(pts, msg);
}
