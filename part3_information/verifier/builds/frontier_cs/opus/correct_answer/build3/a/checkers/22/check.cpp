// Checker for problem 22 (tree decomposition with bags of size <= 4 of tree + outer ring).
#include <bits/stdc++.h>
#include "common.h"
using namespace std;

struct DSU {
    vector<int> p;
    DSU(int n) : p(n) { iota(p.begin(), p.end(), 0); }
    int f(int x) { while (p[x] != x) { p[x] = p[p[x]]; x = p[x]; } return x; }
    bool u(int a, int b) { a = f(a); b = f(b); if (a == b) return false; p[a] = b; return true; }
};

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <in> <out> [ref]");
    Reader in, out;
    if (!in.open(argv[1])) finish(0, "cannot open input");
    if (!out.open(argv[2])) reject("cannot open output");
    string t;
    long long N;
    if (!in.token(t) || !parse_ll(t, N) || N < 2 || N > 10000000) finish(0, "bad input");
    vector<int> deg(N + 1, 0);
    vector<pair<int,int>> edges;  // graph edges that must be covered
    edges.reserve(2 * N);
    for (long long i = 2; i <= N; i++) {
        long long p = 0;
        if (!in.token(t) || !parse_ll(t, p) || p < 1 || p >= i) finish(0, "bad input parent");
        edges.push_back({(int)p, (int)i});
        deg[p]++; deg[i]++;
    }
    vector<int> leaves;
    for (int v = 1; v <= N; v++) if (deg[v] == 1) leaves.push_back(v);
    int k = leaves.size();
    for (int i = 0; i < k; i++) {
        int a = leaves[i], b = leaves[(i + 1) % k];
        if (a != b) edges.push_back({min(a, b), max(a, b)});
    }

    long long K = read_int(out, 1, 4 * N, "K");
    vector<array<int,4>> bag(K + 1);
    vector<unsigned char> bsz(K + 1, 0);
    vector<int> cnt(N + 1, 0);
    vector<uint64_t> pairs;
    pairs.reserve(6 * K);
    for (long long i = 1; i <= K; i++) {
        long long s = read_int(out, 0, 4, "bag size");
        bsz[i] = (unsigned char)s;
        for (int j = 0; j < s; j++) {
            long long v = read_int(out, 1, N, "bag element");
            for (int q = 0; q < j; q++)
                if (bag[i][q] == v) reject("bag " + to_string(i) + " contains a repeated element");
            bag[i][j] = (int)v;
            cnt[v]++;
        }
        for (int a = 0; a < s; a++)
            for (int b = a + 1; b < s; b++) {
                uint64_t x = min(bag[i][a], bag[i][b]), y = max(bag[i][a], bag[i][b]);
                pairs.push_back(x * (uint64_t)(N + 1) + y);
            }
    }
    DSU dsu(K + 1);
    vector<int> ecnt(N + 1, 0);
    for (long long e = 0; e + 1 < K; e++) {
        long long a = read_int(out, 1, K, "tree edge endpoint");
        long long b = read_int(out, 1, K, "tree edge endpoint");
        if (a == b) reject("self-loop in the new tree");
        if (!dsu.u((int)a, (int)b)) reject("the new tree's edges contain a cycle");
        for (int x = 0; x < bsz[a]; x++)
            for (int y = 0; y < bsz[b]; y++)
                if (bag[a][x] == bag[b][y]) ecnt[bag[a][x]]++;
    }
    // K-1 successful unions on K vertices => connected tree.
    for (int v = 1; v <= N; v++) {
        if (cnt[v] == 0) reject("vertex " + to_string(v) + " is in no bag");
        if (ecnt[v] != cnt[v] - 1) reject("bags containing vertex " + to_string(v) + " are not connected in the new tree");
    }
    sort(pairs.begin(), pairs.end());
    for (auto& e : edges) {
        uint64_t key = (uint64_t)e.first * (uint64_t)(N + 1) + (uint64_t)e.second;
        if (!binary_search(pairs.begin(), pairs.end(), key))
            reject("road (" + to_string(e.first) + "," + to_string(e.second) + ") is not covered by any bag");
    }
    double low = 60.0 * max(0.0, (5.0 * N - K) / (2.0 * N));
    double P = band_points(low, 3.0 * N / (double)K);
    char buf[128];
    snprintf(buf, sizeof buf, "OK K=%lld N=%lld", K, N);
    finish(P, buf);
}
