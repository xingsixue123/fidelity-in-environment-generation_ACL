// Checker for problem 6 (IOI World Map).
// Output (per scenario, token based): P, Q[0..P-1], then the P x Q[i] matrix.
#include "common.h"
using namespace chk;

int main(int argc, char **argv) {
    if (argc < 3) finish(0, "usage: check <in> <out> [ref]");
    Reader in, out;
    if (!in.open(argv[1])) finish(0, "cannot open input");
    if (!out.open(argv[2])) fail("cannot open contestant output");
    long long T = readInt(in, 1, 1000000, "T");
    double worst = 100.0;
    std::string info;
    for (long long sc = 0; sc < T; sc++) {
        int N = (int)readInt(in, 1, 1000, "N");
        int M = (int)readInt(in, 0, 1000000, "M");
        std::vector<std::vector<char>> adj(N + 1, std::vector<char>(N + 1, 0));
        std::vector<std::pair<int,int>> pr(M);
        for (int i = 0; i < M; i++) {
            int a = (int)readInt(in, 1, N, "A"), b = (int)readInt(in, 1, N, "B");
            adj[a][b] = adj[b][a] = 1;
            pr[i] = {a, b};
        }
        std::string sid = "scenario " + std::to_string(sc + 1) + ": ";
        int K = (int)readInt(out, 1, 240, "P (map size K, 1..240)");
        for (int i = 0; i < K; i++) {
            long long q = readInt(out, 0, 1000000, "Q[i]");
            if (q != K) fail(sid + "row " + std::to_string(i) + " has length " + std::to_string(q) + " != K=" + std::to_string(K) + " (map must be square)");
        }
        std::vector<std::vector<int>> C(K, std::vector<int>(K));
        for (int i = 0; i < K; i++)
            for (int j = 0; j < K; j++) C[i][j] = (int)readInt(out, 1, N, "cell color (1..N)");
        std::vector<char> seenColor(N + 1, 0);
        std::vector<std::vector<char>> seenPair(N + 1, std::vector<char>(N + 1, 0));
        for (int i = 0; i < K; i++)
            for (int j = 0; j < K; j++) {
                seenColor[C[i][j]] = 1;
                int nb[2][2] = {{i + 1, j}, {i, j + 1}};
                for (auto &d : nb) {
                    if (d[0] >= K || d[1] >= K) continue;
                    int u = C[i][j], v = C[d[0]][d[1]];
                    if (u == v) continue;
                    if (!adj[u][v]) fail(sid + "cells with colors " + std::to_string(u) + " and " + std::to_string(v) + " are adjacent but the countries are not");
                    seenPair[u][v] = seenPair[v][u] = 1;
                }
            }
        for (int c = 1; c <= N; c++)
            if (!seenColor[c]) fail(sid + "color " + std::to_string(c) + " does not appear");
        for (auto &p : pr)
            if (!seenPair[p.first][p.second]) fail(sid + "adjacency (" + std::to_string(p.first) + "," + std::to_string(p.second) + ") is not realised");
        double x = K;
        double L = 60.0 * std::max(0.0, (6.0 - x / N) / 4.5);
        double P;
        if (L <= 60) P = L;
        else P = std::min(100.0, 60 + std::log(1.5 * N / x));
        worst = std::min(worst, P);
        info += " K=" + std::to_string(K) + ",N=" + std::to_string(N);
    }
    finish(worst, "OK" + info);
}
