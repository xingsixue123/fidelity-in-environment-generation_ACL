// Checker for problem 22 (tree decomposition of tree + outer ring, bags of size <= 4, K <= 4N).
#include "chk.h"
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check in out [ref]");
    Reader in(argv[1]), out(argv[2]);
    long long N;
    if (!in.readInt(N, 2, 10000000)) finish(0, "bad input");
    std::vector<int> par(N + 1, 0), deg(N + 1, 0);
    std::vector<std::pair<int,int>> req;
    for (long long i = 2; i <= N; i++) {
        long long p; in.readInt(p, 1, i - 1); par[i] = (int)p;
        deg[p]++; deg[i]++;
        req.push_back({(int)p, (int)i});
    }
    std::vector<int> leaves;
    for (int v = 1; v <= N; v++) if (deg[v] == 1) leaves.push_back(v);
    for (size_t i = 0; i < leaves.size(); i++) {
        int u = leaves[i], v = leaves[(i + 1) % leaves.size()];
        if (u != v) req.push_back({std::min(u, v), std::max(u, v)});
    }

    long long K;
    if (!out.readInt(K, 1, 4 * N)) fail("K missing or not in [1, 4N]");
    std::vector<int> start(K + 1, 0), elems;
    elems.reserve(4 * K);
    std::vector<long long> occ(N + 1, 0);
    std::vector<uint64_t> pairs;
    pairs.reserve(6 * K);
    for (long long i = 0; i < K; i++) {
        long long s;
        if (!out.readInt(s, 0, 4)) fail("bag " + std::to_string(i + 1) + ": size missing or not in [0,4]");
        start[i] = (int)elems.size();
        for (long long j = 0; j < s; j++) {
            long long v;
            if (!out.readInt(v, 1, N)) fail("bag " + std::to_string(i + 1) + ": element missing or not in [1,N]");
            for (int t = start[i]; t < (int)elems.size(); t++)
                if (elems[t] == v) fail("bag " + std::to_string(i + 1) + ": duplicate element " + std::to_string(v));
            elems.push_back((int)v);
            occ[v]++;
        }
        for (int x = start[i]; x < (int)elems.size(); x++)
            for (int y = x + 1; y < (int)elems.size(); y++) {
                uint64_t u = std::min(elems[x], elems[y]), w = std::max(elems[x], elems[y]);
                pairs.push_back(u * (uint64_t)(N + 1) + w);
            }
    }
    start[K] = (int)elems.size();
    // tree edges of the decomposition
    std::vector<int> dsu(K + 1);
    std::iota(dsu.begin(), dsu.end(), 0);
    std::function<int(int)> find = [&](int x) { while (dsu[x] != x) { dsu[x] = dsu[dsu[x]]; x = dsu[x]; } return x; };
    std::vector<long long> ecnt(N + 1, 0);
    for (long long e = 0; e + 1 < K; e++) {
        long long a, b;
        if (!out.readInt(a, 1, K) || !out.readInt(b, 1, K)) fail("edge " + std::to_string(e + 1) + " missing or out of range");
        int ra = find((int)a), rb = find((int)b);
        if (ra == rb) fail("edges do not form a tree (cycle or self-loop at edge " + std::to_string(e + 1) + ")");
        dsu[ra] = rb;
        for (int x = start[a - 1]; x < start[a]; x++)
            for (int y = start[b - 1]; y < start[b]; y++)
                if (elems[x] == elems[y]) ecnt[elems[x]]++;
    }
    if (!out.atEof()) fail("extra data after the edges");
    for (long long j = 1; j <= N; j++) {
        if (occ[j] == 0) fail("vertex " + std::to_string(j) + " is in no bag");
        if (ecnt[j] != occ[j] - 1) fail("bags containing vertex " + std::to_string(j) + " are not connected");
    }
    std::sort(pairs.begin(), pairs.end());
    for (auto& e : req) {
        uint64_t key = (uint64_t)e.first * (uint64_t)(N + 1) + (uint64_t)e.second;
        if (!std::binary_search(pairs.begin(), pairs.end(), key))
            fail("road (" + std::to_string(e.first) + "," + std::to_string(e.second) + ") is not contained in any bag");
    }
    double x = (double)K, A = 3.0 * N;
    double L = 60.0 * std::max(0.0, (5.0 * N - x) / (2.0 * N));
    finish(scoreMin(x, A, L), "OK K=" + std::to_string(K) + " N=" + std::to_string(N));
}
