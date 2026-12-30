// Checker for problem 6 (World Map).
#include "chk.h"
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check in out [ref]");
    Reader in(argv[1]), out(argv[2]);
    long long T;
    if (!in.readInt(T, 1, 1000000)) finish(0, "bad input");
    double total = 0;
    std::string msg;
    for (long long sc = 0; sc < T; sc++) {
        long long N, M;
        in.readInt(N, 1, 1000); in.readInt(M, 0, 1000000);
        std::vector<std::vector<char>> adj(N + 1, std::vector<char>(N + 1, 0));
        std::vector<std::pair<int,int>> pairs;
        for (long long i = 0; i < M; i++) {
            long long a, b; in.readInt(a, 1, N); in.readInt(b, 1, N);
            adj[a][b] = adj[b][a] = 1; pairs.push_back({(int)a, (int)b});
        }
        std::string tag = "scenario " + std::to_string(sc + 1) + ": ";
        long long P;
        if (!out.readInt(P, 1, 240)) fail(tag + "K (number of rows) missing or not in [1,240]");
        for (long long i = 0; i < P; i++) {
            long long q;
            if (!out.readInt(q, 0, 1000000000)) fail(tag + "row length missing/invalid");
            if (q != P) fail(tag + "map is not square (row " + std::to_string(i) + " has length " + std::to_string(q) + ")");
        }
        int K = (int)P;
        std::vector<std::vector<int>> C(K, std::vector<int>(K));
        for (int i = 0; i < K; i++)
            for (int j = 0; j < K; j++) {
                long long v;
                if (!out.readInt(v, 1, N)) fail(tag + "cell value missing or not in [1,N]");
                C[i][j] = (int)v;
            }
        std::vector<char> present(N + 1, 0);
        std::vector<std::vector<char>> seen(N + 1, std::vector<char>(N + 1, 0));
        for (int i = 0; i < K; i++)
            for (int j = 0; j < K; j++) {
                present[C[i][j]] = 1;
                for (int d = 0; d < 2; d++) {
                    int ni = i + (d == 0), nj = j + (d == 1);
                    if (ni >= K || nj >= K) continue;
                    int a = C[i][j], b = C[ni][nj];
                    if (a == b) continue;
                    if (!adj[a][b]) fail(tag + "cells with colours " + std::to_string(a) + " and " + std::to_string(b) + " are adjacent but the countries are not");
                    seen[a][b] = seen[b][a] = 1;
                }
            }
        for (int j = 1; j <= N; j++) if (!present[j]) fail(tag + "colour " + std::to_string(j) + " missing");
        for (auto& pr : pairs) if (!seen[pr.first][pr.second]) fail(tag + "adjacency " + std::to_string(pr.first) + "-" + std::to_string(pr.second) + " not realised");
        double x = K, a = 1.5 * N;
        double L = 60.0 * std::max(0.0, (6.0 - x / N) / 4.5);
        double p = scoreMin(x, a, L);
        total += p;
        msg += tag + "K=" + std::to_string(K) + " N=" + std::to_string(N) + " points=" + std::to_string(p) + "; ";
    }
    if (!out.atEof()) fail("extra data after the last scenario");
    finish(total / T, "OK " + msg);
}
