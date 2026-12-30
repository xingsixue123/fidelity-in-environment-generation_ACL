// Checker for problem 22 (tree decomposition of width <= 3 of a tree plus its leaf ring).
// Output: K, then K bags ("s x1 .. xs"), then K-1 edges of the decomposition tree.
// Bags may be empty; repeated elements are deduplicated; > 4 distinct elements is invalid.
#include "checklib.h"
#include <algorithm>
#include <array>
#include <cstdint>
#include <numeric>
using namespace chk;

static int findp(std::vector<int>& par, int x) {
    while (par[x] != x) { par[x] = par[par[x]]; x = par[x]; }
    return x;
}

int main(int argc, char** argv) {
    if (argc < 3) grader_fail("usage: check <input> <output> [ref]");
    check_output_size(argv[2]);
    FILE* fin = fopen(argv[1], "r");
    if (!fin) grader_fail("cannot open input");
    int N;
    if (fscanf(fin, "%d", &N) != 1 || N < 2) grader_fail("bad input");
    std::vector<int> par(N + 1, 0), deg(N + 1, 0);
    std::vector<std::pair<int, int>> gedges;
    for (int i = 2; i <= N; ++i) {
        if (fscanf(fin, "%d", &par[i]) != 1 || par[i] < 1 || par[i] >= i) grader_fail("bad input");
        deg[i]++, deg[par[i]]++;
        gedges.push_back({par[i], i});
    }
    fclose(fin);
    std::vector<int> leaves;
    for (int v = 1; v <= N; ++v)
        if (deg[v] == 1) leaves.push_back(v);
    int k = (int)leaves.size();
    for (int i = 0; i < k; ++i) {
        int u = leaves[i], v = leaves[(i + 1) % k];
        if (u != v) gedges.push_back({std::min(u, v), std::max(u, v)});
    }

    TokenReader tr(argv[2]);
    if (!tr.ok()) invalid("cannot open output");
    std::string tok;
    long long K;
    if (!tr.next(tok) || tr.lastTooLong() || !parse_int(tok, 1, 4LL * N, K))
        invalid("first token must be K with 1 <= K <= 4N");

    // bags stored as up to 4 sorted distinct elements
    std::vector<std::array<int, 4>> bag(K + 1);
    std::vector<uint8_t> bsz(K + 1, 0);
    for (long long i = 1; i <= K; ++i) {
        long long s;
        std::string where = "bag " + std::to_string(i) + ": ";
        if (!tr.next(tok) || tr.lastTooLong() || !parse_int(tok, 0, (long long)4e18, s))
            invalid(where + "bad size");
        int cnt = 0;
        std::array<int, 4> b{};
        for (long long j = 0; j < s; ++j) {
            long long x;
            if (!tr.next(tok) || tr.lastTooLong() || !parse_int(tok, 1, N, x))
                invalid(where + "bad element");
            bool dup = false;
            for (int t = 0; t < cnt; ++t)
                if (b[t] == x) dup = true;
            if (dup) continue;
            if (cnt == 4) invalid(where + "more than 4 distinct elements");
            b[cnt++] = (int)x;
        }
        std::sort(b.begin(), b.begin() + cnt);
        bag[i] = b;
        bsz[i] = (uint8_t)cnt;
    }
    std::vector<int> dsu(K + 1);
    std::iota(dsu.begin(), dsu.end(), 0);
    std::vector<int> cntBag(N + 1, 0), cntEdge(N + 1, 0);
    for (long long i = 1; i <= K; ++i)
        for (int t = 0; t < bsz[i]; ++t) cntBag[bag[i][t]]++;
    for (long long e = 1; e < K; ++e) {
        long long a, b;
        std::string where = "tree edge " + std::to_string(e) + ": ";
        if (!tr.next(tok) || tr.lastTooLong() || !parse_int(tok, 1, K, a)) invalid(where + "bad endpoint");
        if (!tr.next(tok) || tr.lastTooLong() || !parse_int(tok, 1, K, b)) invalid(where + "bad endpoint");
        int ra = findp(dsu, (int)a), rb = findp(dsu, (int)b);
        if (ra == rb) invalid(where + "creates a cycle (the edges do not form a tree)");
        dsu[ra] = rb;
        // count common elements
        int i = 0, j = 0;
        while (i < bsz[a] && j < bsz[b]) {
            if (bag[a][i] == bag[b][j]) { cntEdge[bag[a][i]]++; ++i; ++j; }
            else if (bag[a][i] < bag[b][j]) ++i;
            else ++j;
        }
    }
    if (!tr.onlyWhitespaceLeft()) invalid("extra output after the tree edges");

    for (int j = 1; j <= N; ++j) {
        if (cntBag[j] == 0) invalid("vertex " + std::to_string(j) + " appears in no bag");
        if (cntEdge[j] != cntBag[j] - 1)
            invalid("bags containing vertex " + std::to_string(j) + " are not connected");
    }
    std::vector<uint64_t> pairs;
    pairs.reserve((size_t)K * 6);
    for (long long i = 1; i <= K; ++i)
        for (int x = 0; x < bsz[i]; ++x)
            for (int y = x + 1; y < bsz[i]; ++y)
                pairs.push_back((uint64_t)bag[i][x] * (uint64_t)(N + 1) + (uint64_t)bag[i][y]);
    std::sort(pairs.begin(), pairs.end());
    for (auto& e : gedges) {
        uint64_t key = (uint64_t)e.first * (uint64_t)(N + 1) + (uint64_t)e.second;
        if (!std::binary_search(pairs.begin(), pairs.end(), key))
            invalid("road (" + std::to_string(e.first) + "," + std::to_string(e.second) +
                    ") is not contained in any bag");
    }

    double x = (double)K;
    double Lx = 60.0 * std::max(0.0, (5.0 * N - x) / (2.0 * N));
    char msg[128];
    snprintf(msg, sizeof msg, "OK K=%lld N=%d", K, N);
    finish(score_min(x, 3.0 * N, Lx), msg);
}
