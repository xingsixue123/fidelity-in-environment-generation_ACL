// Checker for problem 6 (World Map). Output (sample-grader format) per scenario:
//   P / Q[0..P-1] / (blank line) / P rows of Q[i] integers.  Parsed token-wise.
#include "common.h"
#include <algorithm>
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <input> <output> [ref]");
    Reader in(argv[1]);
    long long T;
    if (!in.readInt(T, 1, 1000)) finish(0, "bad input file");
    Reader out(argv[2]);
    double total = 0;
    std::string info;
    for (long long sc = 0; sc < T; ++sc) {
        long long N, M;
        if (!in.readInt(N, 1, 1000) || !in.readInt(M, 0, 1000000)) finish(0, "bad input file");
        std::vector<std::vector<char>> adj(N + 1, std::vector<char>(N + 1, 0)), seen(N + 1, std::vector<char>(N + 1, 0));
        for (long long i = 0; i < M; ++i) {
            long long A, B;
            if (!in.readInt(A, 1, N) || !in.readInt(B, 1, N)) finish(0, "bad input file");
            adj[A][B] = adj[B][A] = 1;
        }
        std::string tag = (T > 1) ? ("scenario " + std::to_string(sc + 1) + ": ") : "";
        long long P;
        if (!out.readLL(P)) fail(tag + "cannot read P (map size)");
        if (P < 1 || P > 240) fail(tag + "K = " + std::to_string(P) + " is outside [1, 240]");
        for (long long i = 0; i < P; ++i) {
            long long Qi;
            if (!out.readLL(Qi)) fail(tag + "cannot read Q[" + std::to_string(i) + "]");
            if (Qi != P) fail(tag + "row " + std::to_string(i) + " has length " + std::to_string(Qi) + " != K (map must be K x K)");
        }
        const int K = (int)P;
        std::vector<std::vector<int>> C(K, std::vector<int>(K));
        std::vector<char> present(N + 1, 0);
        for (int i = 0; i < K; ++i)
            for (int j = 0; j < K; ++j) {
                long long v;
                if (!out.readLL(v)) fail(tag + "cannot read cell (" + std::to_string(i) + "," + std::to_string(j) + ")");
                if (v < 1 || v > N) fail(tag + "cell (" + std::to_string(i) + "," + std::to_string(j) + ") has color out of [1, N]");
                C[i][j] = (int)v;
                present[v] = 1;
            }
        for (long long c = 1; c <= N; ++c)
            if (!present[c]) fail(tag + "color " + std::to_string(c) + " does not appear");
        for (int i = 0; i < K; ++i)
            for (int j = 0; j < K; ++j) {
                int u = C[i][j];
                if (j + 1 < K && C[i][j + 1] != u) {
                    int w = C[i][j + 1];
                    if (!adj[u][w]) fail(tag + "cells (" + std::to_string(i) + "," + std::to_string(j) + ") and (" + std::to_string(i) + "," + std::to_string(j + 1) + ") touch non-adjacent countries");
                    seen[u][w] = seen[w][u] = 1;
                }
                if (i + 1 < K && C[i + 1][j] != u) {
                    int w = C[i + 1][j];
                    if (!adj[u][w]) fail(tag + "cells (" + std::to_string(i) + "," + std::to_string(j) + ") and (" + std::to_string(i + 1) + "," + std::to_string(j) + ") touch non-adjacent countries");
                    seen[u][w] = seen[w][u] = 1;
                }
            }
        for (long long A = 1; A <= N; ++A)
            for (long long B = A + 1; B <= N; ++B)
                if (adj[A][B] && !seen[A][B]) fail(tag + "adjacency (" + std::to_string(A) + "," + std::to_string(B) + ") is not realised on the map");
        double x = K, Nd = (double)N;
        double L = 60.0 * std::max(0.0, (6.0 - x / Nd) / 4.5);
        double pts = bandScore(L, 1.5 * Nd / x);
        total += pts;
        info += tag + "K=" + std::to_string(K) + " N=" + std::to_string(N) + " ";
    }
    finish(total / (double)T, "OK " + info);
}
