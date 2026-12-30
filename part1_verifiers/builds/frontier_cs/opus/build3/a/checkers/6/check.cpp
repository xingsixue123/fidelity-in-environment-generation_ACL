// Checker for problem 6 (World Map).
// usage: check <input> <contestant output> <reference (unused)>
// Output (sample-grader format, per scenario): P, then Q[0..P-1], (blank line),
// then P rows with Q[i] integers.  Parsed token-wise (the blank line is optional).
#include "common.h"
#include <algorithm>

static double scoreK(int K, int N) {
    double x = K;
    double L = 60.0 * std::max(0.0, (6.0 - x / N) / 4.5);
    return logBandMin(x, 1.5 * N, L);
}

int main(int argc, char** argv) {
    if (argc < 3) reject("usage");
    Reader in(argv[1]);
    Reader out(argv[2]);
    int T;
    if (!in.readInt(T, 1, 1000000)) reject("bad input");
    double worst = 100.0;
    std::string info;
    for (int sc = 0; sc < T; sc++) {
        int N, M;
        if (!in.readInt(N, 1, 1000) || !in.readInt(M, 0, 1000000)) reject("bad input");
        std::vector<std::vector<char>> adj(N + 1, std::vector<char>(N + 1, 0));
        std::vector<std::pair<int, int>> E(M);
        for (int i = 0; i < M; i++) {
            int a, b;
            if (!in.readInt(a, 1, N) || !in.readInt(b, 1, N)) reject("bad input");
            adj[a][b] = adj[b][a] = 1;
            E[i] = {a, b};
        }
        int P;
        if (!out.readInt(P, 1, 240)) reject("P missing or not in [1,240]");
        for (int i = 0; i < P; i++) {
            int q;
            if (!out.readInt(q, 0, 1000000)) reject("cannot read Q[i]");
            if (q != P) reject("map is not square (Q[i] != P)");
        }
        const int K = P;
        std::vector<std::vector<int>> C(K, std::vector<int>(K));
        for (int i = 0; i < K; i++)
            for (int j = 0; j < K; j++)
                if (!out.readInt(C[i][j], 1, N)) reject("cell missing or color not in [1,N]");
        std::vector<char> seenColor(N + 1, 0);
        std::vector<std::vector<char>> seenPair(N + 1, std::vector<char>(N + 1, 0));
        for (int i = 0; i < K; i++)
            for (int j = 0; j < K; j++) {
                int c = C[i][j];
                seenColor[c] = 1;
                if (i + 1 < K) {
                    int d = C[i + 1][j];
                    if (c != d) {
                        if (!adj[c][d]) reject("adjacent cells with non-adjacent countries");
                        seenPair[c][d] = seenPair[d][c] = 1;
                    }
                }
                if (j + 1 < K) {
                    int d = C[i][j + 1];
                    if (c != d) {
                        if (!adj[c][d]) reject("adjacent cells with non-adjacent countries");
                        seenPair[c][d] = seenPair[d][c] = 1;
                    }
                }
            }
        for (int c = 1; c <= N; c++)
            if (!seenColor[c]) reject("some country does not appear on the map");
        for (auto& e : E)
            if (!seenPair[e.first][e.second]) reject("some required adjacency is missing");
        double s = scoreK(K, N);
        worst = std::min(worst, s);
        char buf[96];
        snprintf(buf, sizeof buf, "scenario %d: N=%d K=%d points=%.4f; ", sc + 1, N, K, s);
        info += buf;
    }
    finish(worst, ("ok, " + info).c_str());
}
