// Checker for problem 22 (A+B Problem: tree decomposition of tree + outer ring).
// usage: check <input> <contestant output> <reference (unused)>
#include "common.h"
#include <algorithm>
#include <numeric>

struct DSU {
    std::vector<int> p;
    explicit DSU(int n) : p(n) { std::iota(p.begin(), p.end(), 0); }
    int f(int x) { while (p[x] != x) { p[x] = p[p[x]]; x = p[x]; } return x; }
    bool u(int a, int b) { a = f(a); b = f(b); if (a == b) return false; p[a] = b; return true; }
};

int main(int argc, char** argv) {
    if (argc < 3) reject("usage");
    Reader in(argv[1]);
    int N;
    if (!in.readInt(N, 2, 10000000)) reject("bad input");
    std::vector<int> deg(N + 1, 0);
    std::vector<std::pair<int, int>> edges;
    edges.reserve(2 * N);
    for (int i = 2; i <= N; i++) {
        int p;
        if (!in.readInt(p, 1, i - 1)) reject("bad input");
        deg[p]++;
        deg[i]++;
        edges.push_back({p, i});
    }
    std::vector<int> leaves;
    for (int v = 1; v <= N; v++)
        if (deg[v] == 1) leaves.push_back(v);
    int k = (int)leaves.size();
    for (int i = 0; i < k; i++) {
        int a = leaves[i], b = leaves[(i + 1) % k];
        if (a != b) edges.push_back({std::min(a, b), std::max(a, b)});
    }

    Reader out(argv[2]);
    long long Kll;
    if (!out.readLL(Kll)) reject("cannot read K");
    if (Kll < 1 || Kll > 4LL * N) reject("K not in [1,4N]");
    const int K = (int)Kll;
    // bags stored as fixed 4-slot arrays (0 = empty slot)
    std::vector<int> bag((size_t)K * 4, 0);
    std::vector<unsigned char> bsz(K, 0);
    std::vector<int> cnt(N + 1, 0);
    std::vector<unsigned long long> pairs;
    pairs.reserve((size_t)K * 6);
    for (int i = 0; i < K; i++) {
        int s;
        if (!out.readInt(s, 0, 4)) reject("bag size missing or not in [0,4]");
        int* b = &bag[(size_t)i * 4];
        for (int t = 0; t < s; t++) {
            int x;
            if (!out.readInt(x, 1, N)) reject("bag element missing or not in [1,N]");
            for (int q = 0; q < t; q++)
                if (b[q] == x) reject("duplicate element inside a bag");
            b[t] = x;
        }
        bsz[i] = (unsigned char)s;
        for (int t = 0; t < s; t++) {
            cnt[b[t]]++;
            for (int q = t + 1; q < s; q++) {
                unsigned long long a = std::min(b[t], b[q]), c = std::max(b[t], b[q]);
                pairs.push_back(a * (unsigned long long)(N + 1) + c);
            }
        }
    }
    std::vector<int> ecnt(N + 1, 0);
    DSU dsu(K);
    for (int i = 0; i + 1 < K; i++) {
        int a, b;
        if (!out.readInt(a, 1, K) || !out.readInt(b, 1, K)) reject("tree edge missing or out of range");
        a--; b--;
        if (a == b) reject("self-loop in the new tree");
        if (!dsu.u(a, b)) reject("the new tree contains a cycle");
        const int* A = &bag[(size_t)a * 4];
        const int* B = &bag[(size_t)b * 4];
        for (int s = 0; s < bsz[a]; s++)
            for (int t = 0; t < bsz[b]; t++)
                if (A[s] == B[t]) ecnt[A[s]]++;
    }
    for (int j = 1; j <= N; j++) {
        if (cnt[j] == 0) reject("some vertex appears in no bag");
        if (ecnt[j] != cnt[j] - 1) reject("bags containing some vertex are not connected");
    }
    std::sort(pairs.begin(), pairs.end());
    for (auto& e : edges) {
        unsigned long long key = (unsigned long long)e.first * (unsigned long long)(N + 1) + e.second;
        if (!std::binary_search(pairs.begin(), pairs.end(), key)) reject("some road is not covered by a bag");
    }
    double x = K;
    double L = 60.0 * std::max(0.0, (5.0 * N - x) / (2.0 * N));
    double pts = logBandMin(x, 3.0 * N, L);
    char msg[128];
    snprintf(msg, sizeof msg, "ok, N=%d K=%d", N, K);
    finish(pts, msg);
}
