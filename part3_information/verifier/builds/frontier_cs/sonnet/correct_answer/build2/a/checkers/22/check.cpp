// Checker for problem 22 (A+B Problem): tree decomposition of (tree + outer ring) with bags of size <= 4 and K <= 4N bags.
// usage: check <input> <output> <reference(unused)>
#include "reader.h"
using namespace std;
typedef unsigned long long u64;

int main(int argc, char** argv) {
    if (argc < 3) { emit_points(0); return 0; }
    try {
        Reader in(argv[1]);
        long long N;
        if (!in.readInt(N) || N < 2 || N > 5000000) { puts("bad input"); emit_points(0); return 0; }
        vector<int> par(N + 1, 0), deg(N + 1, 0);
        vector<pair<int, int>> gedges;
        for (long long i = 1; i < N; i++) {
            long long p;
            if (!in.readInt(p)) { puts("bad input"); emit_points(0); return 0; }
            par[i + 1] = (int)p; deg[p]++; deg[i + 1]++;
            gedges.push_back({(int)p, (int)(i + 1)});
        }
        vector<int> leaves;
        for (int v = 1; v <= N; v++) if (deg[v] == 1) leaves.push_back(v);
        int k = (int)leaves.size();
        for (int i = 0; i < k; i++) { int a = leaves[i], b = leaves[(i + 1) % k]; if (a != b) gedges.push_back({a, b}); }

        Reader out(argv[2], 1 << 28);
        if (!out.opened()) { puts("cannot open output"); emit_points(0); return 0; }
        long long K;
        if (!out.readInt(K)) { puts("missing K"); emit_points(0); return 0; }
        if (K < 1 || K > 4 * N) { printf("K=%lld out of range\n", K); emit_points(0); return 0; }
        vector<array<int, 4>> bag(K);
        vector<char> bsz(K);
        vector<long long> cntV(N + 1, 0), cntE(N + 1, 0);
        vector<u64> pairs;
        pairs.reserve(6 * K);
        for (long long i = 0; i < K; i++) {
            long long s;
            if (!out.readInt(s)) { printf("truncated bag list at bag %lld\n", i + 1); emit_points(0); return 0; }
            if (s < 0 || s > 4) { printf("bag %lld has size %lld\n", i + 1, s); emit_points(0); return 0; }
            bsz[i] = (char)s;
            for (int j = 0; j < s; j++) {
                long long v;
                if (!out.readInt(v)) { printf("truncated bag %lld\n", i + 1); emit_points(0); return 0; }
                if (v < 1 || v > N) { printf("bag %lld: element %lld out of range\n", i + 1, v); emit_points(0); return 0; }
                for (int t = 0; t < j; t++) if (bag[i][t] == v) { printf("bag %lld: duplicate element %lld\n", i + 1, v); emit_points(0); return 0; }
                bag[i][j] = (int)v;
                cntV[v]++;
            }
            for (int a = 0; a < s; a++) for (int b = a + 1; b < s; b++) {
                u64 x = bag[i][a], y = bag[i][b]; if (x > y) swap(x, y);
                pairs.push_back(x * (u64)(N + 1) + y);
            }
        }
        // new tree edges
        vector<int> dsu(K);
        iota(dsu.begin(), dsu.end(), 0);
        auto find = [&](int x) { while (dsu[x] != x) { dsu[x] = dsu[dsu[x]]; x = dsu[x]; } return x; };
        for (long long i = 0; i + 1 < K; i++) {
            long long a, b;
            if (!out.readInt(a) || !out.readInt(b)) { puts("truncated edge list"); emit_points(0); return 0; }
            if (a < 1 || a > K || b < 1 || b > K || a == b) { printf("bad edge %lld %lld\n", a, b); emit_points(0); return 0; }
            int ra = find((int)a - 1), rb = find((int)b - 1);
            if (ra == rb) { puts("edges contain a cycle / duplicate edge: not a tree"); emit_points(0); return 0; }
            dsu[ra] = rb;
            int s1 = bsz[a - 1], s2 = bsz[b - 1];
            for (int x = 0; x < s1; x++) for (int y = 0; y < s2; y++) if (bag[a - 1][x] == bag[b - 1][y]) cntE[bag[a - 1][x]]++;
        }
        if (!out.atEOF()) { puts("trailing garbage"); emit_points(0); return 0; }
        if (out.overflow) { puts("output too large"); emit_points(0); return 0; }
        // every vertex's bag set non-empty and connected
        for (int v = 1; v <= N; v++) {
            if (cntV[v] == 0) { printf("vertex %d is in no bag\n", v); emit_points(0); return 0; }
            if (cntV[v] - cntE[v] != 1) { printf("bags containing vertex %d are not connected\n", v); emit_points(0); return 0; }
        }
        sort(pairs.begin(), pairs.end());
        for (auto& e : gedges) {
            u64 x = e.first, y = e.second; if (x > y) swap(x, y);
            if (!binary_search(pairs.begin(), pairs.end(), x * (u64)(N + 1) + y)) { printf("road (%d,%d) not covered by any bag\n", e.first, e.second); emit_points(0); return 0; }
        }
        double x = (double)K, n = (double)N;
        double L = 60.0 * max(0.0, (5.0 * n - x) / (2.0 * n)), P;
        if (L <= 60) P = L; else P = min(100.0, 60 + log(3.0 * n / x));
        printf("N=%lld K=%lld\n", N, K);
        emit_points(P);
    } catch (...) {
        emit_points(0);
    }
    return 0;
}
