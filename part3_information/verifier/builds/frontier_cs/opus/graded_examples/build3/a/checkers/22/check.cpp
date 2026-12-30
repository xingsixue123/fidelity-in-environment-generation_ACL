// Checker for problem 22 (tree decomposition of tree + outer ring, bags <= 4).
#include <bits/stdc++.h>
#include "tokreader.h"
using namespace std;

static int findp(vector<int>& p, int x) { while (p[x] != x) { p[x] = p[p[x]]; x = p[x]; } return x; }

int main(int argc, char** argv) {
    if (argc < 3) emit_points(0);
    FILE* fi = fopen(argv[1], "r");
    if (!fi) emit_points(0);
    int N; if (fscanf(fi, "%d", &N) != 1) emit_points(0);
    vector<pair<int,int>> edges;
    vector<int> deg(N + 1, 0);
    for (int i = 2; i <= N; i++) { int p; if (fscanf(fi, "%d", &p) != 1) emit_points(0); edges.push_back({p, i}); deg[p]++; deg[i]++; }
    fclose(fi);
    vector<int> leaves;
    for (int v = 1; v <= N; v++) if (deg[v] == 1) leaves.push_back(v);
    int k = leaves.size();
    for (int i = 0; i < k; i++) edges.push_back({leaves[i], leaves[(i + 1) % k]});

    TokReader R(argv[2]);
    long long K;
    if (!R.readInt(K)) emit_points(0);
    if (K < 1 || K > 4LL * N) emit_points(0);
    vector<array<int,4>> bag(K);
    vector<int> bsz(K);
    vector<int> occ(N + 1, 0);
    vector<uint64_t> pairs; pairs.reserve(K * 6);
    for (long long i = 0; i < K; i++) {
        long long s; if (!R.readInt(s)) emit_points(0);
        if (s < 0 || s > 4) emit_points(0);
        bsz[i] = (int)s;
        for (int t = 0; t < s; t++) {
            long long v; if (!R.readInt(v)) emit_points(0);
            if (v < 1 || v > N) emit_points(0);
            for (int u = 0; u < t; u++) if (bag[i][u] == v) emit_points(0);  // duplicate element
            bag[i][t] = (int)v;
            occ[v]++;
        }
        for (int a = 0; a < s; a++) for (int b = a + 1; b < s; b++) {
            uint64_t x = bag[i][a], y = bag[i][b]; if (x > y) swap(x, y);
            pairs.push_back((x << 32) | y);
        }
    }
    for (int v = 1; v <= N; v++) if (occ[v] == 0) emit_points(0);
    vector<int> dsu(K); iota(dsu.begin(), dsu.end(), 0);
    vector<int> cnt(N + 1, 0);
    for (long long i = 0; i + 1 < K; i++) {
        long long a, b;
        if (!R.readInt(a) || !R.readInt(b)) emit_points(0);
        if (a < 1 || a > K || b < 1 || b > K || a == b) emit_points(0);
        a--; b--;
        int ra = findp(dsu, a), rb = findp(dsu, b);
        if (ra == rb) emit_points(0);  // cycle
        dsu[ra] = rb;
        for (int x = 0; x < bsz[a]; x++) for (int y = 0; y < bsz[b]; y++) if (bag[a][x] == bag[b][y]) cnt[bag[a][x]]++;
    }
    if (!R.atEOF()) emit_points(0);
    // K-1 acyclic edges on K vertices => tree
    for (int v = 1; v <= N; v++) if (cnt[v] != occ[v] - 1) emit_points(0);
    sort(pairs.begin(), pairs.end());
    pairs.erase(unique(pairs.begin(), pairs.end()), pairs.end());
    for (auto& e : edges) {
        uint64_t x = e.first, y = e.second; if (x > y) swap(x, y);
        if (x == y) continue;
        if (!binary_search(pairs.begin(), pairs.end(), (x << 32) | y)) emit_points(0);
    }
    double X = (double)K;
    double L = 60.0 * max(0.0, (5.0 * N - X) / (2.0 * N));
    if (L <= 60) emit_points(L);
    emit_points(min(100.0, 60.0 + log(3.0 * N / X)));
}
