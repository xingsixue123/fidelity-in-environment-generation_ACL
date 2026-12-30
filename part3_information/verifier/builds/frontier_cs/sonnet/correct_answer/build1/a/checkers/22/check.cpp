// Problem 22 (A+B Problem): tree decomposition of "tree + outer ring" graph with bags of size <= 4 and K <= 4N bags.
#include "ckcommon.h"
using namespace std;

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    Reader in;
    if (!in.open(argv[1])) finish(0, "cannot open input");
    long long N;
    if (!in.readInt(N) || N < 2 || N > 5000000) finish(0, "bad input");
    vector<int> deg(N + 1, 0);
    vector<pair<int,int>> edges;  // graph edges: tree edges + ring edges
    for (int i = 1; i < N; i++) {
        long long p;
        if (!in.readInt(p) || p < 1 || p > i) finish(0, "bad input");
        edges.push_back({(int)p, i + 1});
        deg[p]++; deg[i + 1]++;
    }
    vector<int> leaves;
    for (int v = 1; v <= N; v++) if (deg[v] == 1) leaves.push_back(v);
    int k = leaves.size();
    for (int i = 0; i < k; i++) {
        int a = leaves[i], b = leaves[(i + 1) % k];
        if (a != b) edges.push_back({a, b});
    }
    vector<unsigned long long> keys;
    keys.reserve(edges.size());
    for (auto& e : edges) {
        unsigned long long a = min(e.first, e.second), b = max(e.first, e.second);
        keys.push_back(a * (unsigned long long)(N + 1) + b);
    }
    sort(keys.begin(), keys.end());
    keys.erase(unique(keys.begin(), keys.end()), keys.end());
    vector<char> covered(keys.size(), 0);

    Reader out;
    if (!out.open(argv[2], 96ULL << 20)) finish(0, "cannot open output");
    long long K;
    if (!out.readInt(K)) finish(0, "missing K");
    if (K < 1 || K > 4 * N) finish(0, "K out of range [1, 4N]");
    vector<array<int,4>> bag(K + 1);
    vector<unsigned char> bsz(K + 1, 0);
    vector<int> occ(N + 1, 0), inner(N + 1, 0);
    for (long long i = 1; i <= K; i++) {
        long long s;
        if (!out.readInt(s)) finish(0, "missing bag");
        if (s < 0 || s > 4) finish(0, "bag size out of range");
        bsz[i] = (unsigned char)s;
        for (int j = 0; j < s; j++) {
            long long v;
            if (!out.readInt(v)) finish(0, "missing bag element");
            if (v < 1 || v > N) finish(0, "bag element out of range");
            for (int t = 0; t < j; t++) if (bag[i][t] == v) finish(0, "duplicate element inside a bag");
            bag[i][j] = (int)v;
            occ[v]++;
        }
        for (int a = 0; a < s; a++) for (int b = a + 1; b < s; b++) {
            unsigned long long x = min(bag[i][a], bag[i][b]), y = max(bag[i][a], bag[i][b]);
            unsigned long long key = x * (unsigned long long)(N + 1) + y;
            auto it = lower_bound(keys.begin(), keys.end(), key);
            if (it != keys.end() && *it == key) covered[it - keys.begin()] = 1;
        }
    }
    // the new tree
    vector<int> par(K + 1);
    iota(par.begin(), par.end(), 0);
    function<int(int)> find = [&](int x) { while (par[x] != x) { par[x] = par[par[x]]; x = par[x]; } return x; };
    for (long long i = 0; i + 1 < K; i++) {
        long long a, b;
        if (!out.readInt(a) || !out.readInt(b)) finish(0, "missing tree edge");
        if (a < 1 || a > K || b < 1 || b > K || a == b) finish(0, "invalid tree edge");
        int ra = find((int)a), rb = find((int)b);
        if (ra == rb) finish(0, "tree edges contain a cycle / duplicate");
        par[ra] = rb;
        // count edges inside S_j for every j in both bags
        for (int s = 0; s < bsz[a]; s++) for (int t = 0; t < bsz[b]; t++) if (bag[a][s] == bag[b][t]) inner[bag[a][s]]++;
    }
    for (size_t i = 0; i < keys.size(); i++) if (!covered[i]) finish(0, "a road is not contained in any bag");
    for (int j = 1; j <= N; j++) {
        if (occ[j] == 0) finish(0, "a vertex appears in no bag");
        if (occ[j] - inner[j] != 1) finish(0, "bags containing a vertex are not connected");
    }
    double X = (double)K, n = (double)N;
    double L = 60.0 * max(0.0, (5.0 * n - X) / (2.0 * n));
    double P = logBand(L, 3.0 * n / X);
    char b[128]; snprintf(b, sizeof b, "ok: K=%lld K/N=%.4f", K, X / n);
    finish(P, b);
}
