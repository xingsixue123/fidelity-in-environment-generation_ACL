// Problem 22 (A+B Problem): tree decomposition with bags of <= 4 vertices of "tree + outer ring" graph; minimise #bags K.
// usage: check <input> <contestant output> <reference (unused)>
#include "tok.h"

int main(int argc, char** argv) {
    install_guard();
    if (argc < 3) grader_failure("usage");
    FILE* fin = fopen(argv[1], "r");
    if (!fin) grader_failure("cannot open input");
    int N;
    if (fscanf(fin, "%d", &N) != 1 || N < 2) grader_failure("bad input");
    vector<int> deg(N + 1, 0);
    vector<pair<int, int>> edges;  // graph edges to be covered
    for (int i = 1; i < N; i++) {
        int pi;
        if (fscanf(fin, "%d", &pi) != 1) grader_failure("bad input parent");
        edges.push_back({pi, i + 1});
        deg[pi]++;
        deg[i + 1]++;
    }
    fclose(fin);
    vector<int> leaves;
    for (int v = 1; v <= N; v++) if (deg[v] == 1) leaves.push_back(v);
    int k = leaves.size();
    for (int i = 0; i < k; i++) {
        int a = leaves[i], b = leaves[(i + 1) % k];
        if (a != b) edges.push_back({a, b});
    }

    Reader rd(argv[2]);
    if (!rd.opened()) fail("cannot open output");
    IntIn in(rd);
    long long K;
    if (!in.next(K)) fail("empty output");
    if (K < 1 || K > 4LL * N) fail("K out of range [1,4N]");
    vector<array<int, 4>> bag(K + 1);
    vector<unsigned char> bsz(K + 1, 0);
    vector<int> nodeCnt(N + 1, 0), edgeCnt(N + 1, 0);
    vector<uint64_t> pairs;
    pairs.reserve(K * 3);
    for (long long i = 1; i <= K; i++) {
        long long sz = in.need("bag size");
        if (sz < 0) fail("negative bag size");
        int dc = 0;
        array<int, 4> cur = {0, 0, 0, 0};
        for (long long t = 0; t < sz; t++) {
            long long v = in.need("bag element");
            if (v < 1 || v > N) fail("bag element out of range [1,N]");
            bool dup = false;
            for (int z = 0; z < dc; z++) if (cur[z] == v) dup = true;
            if (dup) continue;            // repeated elements are deduplicated
            if (dc == 4) fail("bag " + to_string(i) + " has more than 4 distinct elements");
            cur[dc++] = (int)v;
        }
        sort(cur.begin(), cur.begin() + dc);
        bag[i] = cur;
        bsz[i] = dc;
        for (int z = 0; z < dc; z++) {
            nodeCnt[cur[z]]++;
            for (int w = z + 1; w < dc; w++) pairs.push_back(((uint64_t)cur[z] << 32) | (uint32_t)cur[w]);
        }
    }
    // tree edges of the new tree
    vector<int> uf(K + 1);
    iota(uf.begin(), uf.end(), 0);
    function<int(int)> find = [&](int x) {
        while (uf[x] != x) { uf[x] = uf[uf[x]]; x = uf[x]; }
        return x;
    };
    for (long long i = 0; i + 1 < K; i++) {
        long long a = in.need("edge a"), b = in.need("edge b");
        if (a < 1 || a > K || b < 1 || b > K || a == b) fail("bad tree edge");
        int ra = find((int)a), rb = find((int)b);
        if (ra == rb) fail("the K-1 edges contain a cycle (not a tree)");
        uf[ra] = rb;
        // common elements of both bags
        for (int z = 0; z < bsz[a]; z++)
            for (int w = 0; w < bsz[b]; w++)
                if (bag[a][z] == bag[b][w]) edgeCnt[bag[a][z]]++;
    }
    if (!rd.only_ws_left()) fail("extra output after the answer");
    // vertex sets must be non-empty and connected in the new tree (forest-induced: components = nodes - edges)
    for (int v = 1; v <= N; v++) {
        if (nodeCnt[v] == 0) fail("vertex " + to_string(v) + " appears in no bag");
        if (nodeCnt[v] - edgeCnt[v] != 1) fail("bags containing vertex " + to_string(v) + " are not connected");
    }
    sort(pairs.begin(), pairs.end());
    for (auto& e : edges) {
        int a = min(e.first, e.second), b = max(e.first, e.second);
        uint64_t key = ((uint64_t)a << 32) | (uint32_t)b;
        if (!binary_search(pairs.begin(), pairs.end(), key)) fail("edge (" + to_string(a) + "," + to_string(b) + ") is not covered by any bag");
    }
    double x = (double)K;
    double Lx = 60.0 * max(0.0, (5.0 * N - x) / (2.0 * N)), P;
    if (Lx <= 60.0) P = Lx;
    else P = min(100.0, 60.0 + log(3.0 * N / x));
    char buf[100];
    snprintf(buf, sizeof buf, "ok: N=%d K=%lld", N, K);
    finish(P, buf);
}
