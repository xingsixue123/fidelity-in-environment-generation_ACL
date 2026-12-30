// Checker for problem 6 (World Map).
// usage: check <input> <contestant output> <reference (unused)>
//
// Output (per scenario of the input, the test files have exactly one):
//   K, then K row lengths (each must equal K), then K*K colours.  Whitespace is free.
#include <bits/stdc++.h>
#include "common.h"
using namespace chk;

static double score_k(long long K, int N) {
    double x = (double)K;
    double a = 1.5 * N;
    double L = 60.0 * std::max(0.0, (6.0 - x / N) / 4.5);
    if (L <= 60.0) return L;
    return log_band(a / x);
}

int main(int argc, char** argv) {
    if (argc < 3) grader_fail("usage: check <input> <output> [ref]");
    FILE* fi = fopen(argv[1], "r");
    if (!fi) grader_fail("cannot open input");
    int T;
    if (fscanf(fi, "%d", &T) != 1 || T < 1 || T > 1000) grader_fail("bad input: T");
    struct Sc { int N, M; std::vector<int> A, B; };
    std::vector<Sc> sc(T);
    for (auto& s : sc) {
        if (fscanf(fi, "%d %d", &s.N, &s.M) != 2 || s.N < 1 || s.N > 1000 || s.M < 0) grader_fail("bad input: N M");
        s.A.resize(s.M);
        s.B.resize(s.M);
        for (int i = 0; i < s.M; i++)
            if (fscanf(fi, "%d %d", &s.A[i], &s.B[i]) != 2 || s.A[i] < 1 || s.B[i] > s.N || s.A[i] >= s.B[i])
                grader_fail("bad input: edge");
    }
    fclose(fi);

    Reader r(argv[2]);
    if (!r.opened()) invalid("cannot open contestant output");
    double total = 0;
    std::string info;
    for (int t = 0; t < T; t++) {
        const Sc& s = sc[t];
        int N = s.N;
        std::vector<std::vector<char>> adj(N + 1, std::vector<char>(N + 1, 0));
        for (int i = 0; i < s.M; i++) adj[s.A[i]][s.B[i]] = adj[s.B[i]][s.A[i]] = 1;

        long long K = need_int(r, "K", 1, 240);
        for (long long i = 0; i < K; i++) {
            long long q = need_int(r, "row length Q[i]", 0, 1000000000LL);
            if (q != K) invalid("row length Q[" + std::to_string(i) + "] = " + std::to_string(q) + " differs from K");
        }
        std::vector<std::vector<int>> C(K, std::vector<int>(K));
        for (long long i = 0; i < K; i++)
            for (long long j = 0; j < K; j++) C[i][j] = (int)need_int(r, "colour", 1, N);

        std::vector<char> present(N + 1, 0);
        std::vector<std::vector<char>> seen(N + 1, std::vector<char>(N + 1, 0));
        for (int i = 0; i < K; i++)
            for (int j = 0; j < K; j++) {
                present[C[i][j]] = 1;
                const int di[2] = {0, 1}, dj[2] = {1, 0};
                for (int d = 0; d < 2; d++) {
                    int ni = i + di[d], nj = j + dj[d];
                    if (ni >= K || nj >= K) continue;
                    int a = C[i][j], b = C[ni][nj];
                    if (a == b) continue;
                    if (!adj[a][b])
                        invalid("cells (" + std::to_string(i) + "," + std::to_string(j) + ") and (" + std::to_string(ni) +
                                "," + std::to_string(nj) + ") have non-adjacent colours " + std::to_string(a) + " and " +
                                std::to_string(b));
                    seen[a][b] = seen[b][a] = 1;
                }
            }
        for (int c = 1; c <= N; c++)
            if (!present[c]) invalid("colour " + std::to_string(c) + " does not appear");
        for (int i = 0; i < s.M; i++)
            if (!seen[s.A[i]][s.B[i]])
                invalid("adjacent countries " + std::to_string(s.A[i]) + " and " + std::to_string(s.B[i]) +
                        " never touch");
        total += score_k(K, N);
        info += " K=" + std::to_string(K) + "(N=" + std::to_string(N) + ")";
    }
    need_eof(r);
    finish(total / T, "OK:" + info);
}
