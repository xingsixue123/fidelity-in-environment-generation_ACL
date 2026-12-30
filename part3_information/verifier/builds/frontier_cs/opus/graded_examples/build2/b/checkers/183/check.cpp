// Checker for problem 183: Maximum Independent Set.
#include "tok.h"
#include <vector>
#include <algorithm>

int main(int argc, char **argv) {
    if (argc < 3) zero("usage: check <in> <out> [ref]");
    Reader in(argv[1]);
    long long N, M;
    if (!in.readInt(N) || !in.readInt(M) || N < 1) zero("bad input");
    std::vector<int> eu, ev; eu.reserve(M); ev.reserve(M);
    for (long long i = 0; i < M; i++) {
        long long u, v;
        if (!in.readInt(u) || !in.readInt(v)) zero("bad input edges");
        eu.push_back((int)u); ev.push_back((int)v);
    }
    long long R = -1;
    if (argc >= 4) { Reader rf(argv[3]); long long v; if (rf.readInt(v) && v > 0) R = v; }
    if (R <= 0) {
        // fallback only (refs are shipped for all official tests): greedy minimum-degree independent set
        std::vector<std::vector<int>> adj(N + 1);
        for (size_t i = 0; i < eu.size(); i++) if (eu[i] >= 1 && eu[i] <= N && ev[i] >= 1 && ev[i] <= N && eu[i] != ev[i]) { adj[eu[i]].push_back(ev[i]); adj[ev[i]].push_back(eu[i]); }
        std::vector<int> ord(N); for (int i = 0; i < N; i++) ord[i] = i + 1;
        std::sort(ord.begin(), ord.end(), [&](int a, int b) { return adj[a].size() < adj[b].size(); });
        std::vector<char> blocked(N + 1, 0); R = 0;
        for (int v : ord) if (!blocked[v]) { R++; blocked[v] = 1; for (int w : adj[v]) blocked[w] = 1; }
        if (R <= 0) R = 1;
    }

    Reader out(argv[2]);
    std::vector<char> x(N + 1, 0);
    long long K = 0;
    for (long long i = 1; i <= N; i++) {
        long long v;
        if (!out.readInt(v)) zero("cannot read x_i (expected exactly N values 0/1)");
        if (v != 0 && v != 1) zero("x_i not in {0,1}");
        x[i] = (char)v; K += v;
    }
    if (!out.atEof()) zero("extra data after N values");
    for (size_t i = 0; i < eu.size(); i++) {
        int u = eu[i], v = ev[i];
        if (u >= 1 && u <= N && v >= 1 && v <= N && x[u] && x[v]) {
            char b[120]; std::snprintf(b, sizeof b, "edge %d-%d has both endpoints selected", u, v); zero(b);
        }
    }
    double L = 60.0 * (double)K / (double)R, P;
    if (L <= 60) P = std::max(0.0, L);
    else P = std::min(100.0, 60.0 + std::log((double)K / (double)R));
    char b[160]; std::snprintf(b, sizeof b, "valid: K=%lld reference R=%lld", K, R);
    finish(P, b);
}
