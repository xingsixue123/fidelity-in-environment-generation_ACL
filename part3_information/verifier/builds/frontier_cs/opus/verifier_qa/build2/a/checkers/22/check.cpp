// Checker for problem 22 (tree decomposition of tree + outer ring, bags <= 4).
// Usage: check <input> <output> <ref>
#include "tokreader.h"
#include <vector>
#include <array>
#include <unordered_set>
#include <algorithm>
#include <numeric>

static void fail(const char* why) { printf("INVALID: %s\n", why); emitPoints(0); exit(0); }

struct DSU {
    std::vector<int> p;
    explicit DSU(int n) : p(n) { std::iota(p.begin(), p.end(), 0); }
    int f(int x) { while (p[x] != x) { p[x] = p[p[x]]; x = p[x]; } return x; }
    bool u(int a, int b) { a = f(a); b = f(b); if (a == b) return false; p[a] = b; return true; }
};

int main(int argc, char** argv) {
    if (argc < 3) { emitPoints(0); return 0; }
    TokReader in(argv[1]);
    long long N;
    if (!in.ok || !in.readInt(N) || N < 2) { printf("bad input\n"); emitPoints(0); return 1; }
    std::vector<std::pair<int,int>> edges;
    std::vector<int> deg(N + 1, 0);
    for (long long i = 2; i <= N; i++) {
        long long p; if (!in.readInt(p) || p < 1 || p >= i) { printf("bad input\n"); emitPoints(0); return 1; }
        edges.push_back({(int)p, (int)i}); deg[p]++; deg[i]++;
    }
    std::vector<int> leaves;
    for (int v = 1; v <= N; v++) if (deg[v] == 1) leaves.push_back(v);   // increasing order
    int k = (int)leaves.size();
    for (int i = 0; i < k; i++) {
        int a = leaves[i], b = leaves[(i + 1) % k];
        if (a != b) edges.push_back({std::min(a, b), std::max(a, b)});
    }

    TokReader out(argv[2]);
    if (!out.ok) fail("cannot open output");
    long long K;
    if (!out.readInt(K)) fail("cannot read K");
    if (K < 1 || K > 4 * N) fail("K out of range [1,4N]");
    std::vector<std::array<int,4>> bag(K);
    std::vector<unsigned char> bsz(K, 0);
    std::vector<int> cnt(N + 1, 0);
    for (long long i = 0; i < K; i++) {
        long long s;
        if (!out.readInt(s)) fail("cannot read bag size");
        if (s < 0) fail("negative bag size");
        int m = 0;
        for (long long j = 0; j < s; j++) {
            long long x;
            if (!out.readInt(x)) fail("cannot read bag element");
            if (x < 1 || x > N) fail("bag element out of range");
            bool dup = false;
            for (int t = 0; t < m; t++) if (bag[i][t] == x) { dup = true; break; }
            if (dup) continue;                       // repeated elements are deduplicated
            if (m == 4) fail("bag with more than 4 distinct elements");
            bag[i][m++] = (int)x;
        }
        bsz[i] = (unsigned char)m;
        for (int t = 0; t < m; t++) cnt[bag[i][t]]++;
    }
    std::vector<int> ecnt(N + 1, 0);
    DSU dsu((int)K);
    for (long long i = 0; i + 1 < K; i++) {
        long long a, b;
        if (!out.readInt(a) || !out.readInt(b)) fail("cannot read tree edge");
        if (a < 1 || a > K || b < 1 || b > K) fail("tree edge endpoint out of range");
        if (a == b) fail("self-loop in tree");
        if (!dsu.u((int)a - 1, (int)b - 1)) fail("tree edges contain a cycle (not a tree)");
        const auto& A = bag[a - 1]; const auto& B = bag[b - 1];
        for (int s = 0; s < bsz[a - 1]; s++) for (int t = 0; t < bsz[b - 1]; t++) if (A[s] == B[t]) ecnt[A[s]]++;
    }
    if (!out.atEndOnlyWs()) fail("extra output after answer");
    // K-1 edges without a cycle => spanning tree.
    for (int v = 1; v <= N; v++) {
        if (cnt[v] == 0) fail("some vertex appears in no bag");
        if (ecnt[v] != cnt[v] - 1) fail("bags containing some vertex are not connected");
    }
    // edge coverage
    std::unordered_set<unsigned long long> pairs;
    pairs.reserve((size_t)K * 6 + 16);
    for (long long i = 0; i < K; i++)
        for (int s = 0; s < bsz[i]; s++) for (int t = s + 1; t < bsz[i]; t++) {
            unsigned long long a = std::min(bag[i][s], bag[i][t]), b = std::max(bag[i][s], bag[i][t]);
            pairs.insert(a << 20 | b);
        }
    for (auto& e : edges) {
        unsigned long long a = e.first, b = e.second;
        if (!pairs.count(a << 20 | b)) fail("some road is not covered by any bag");
    }
    double x = (double)K, a = 3.0 * N;
    double Lx = 60.0 * std::max(0.0, (5.0 * N - x) / (2.0 * N));
    double P = scoreMinimize(x, a, Lx);
    printf("N=%lld K=%lld points=%.6f\n", N, K, P);
    emitPoints(P);
    return 0;
}
