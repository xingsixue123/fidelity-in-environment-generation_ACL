// Checker for problem 6 (World Map). Usage: check <input> <output> <ref>
#include "tokreader.h"
#include <vector>
#include <set>
#include <algorithm>

static void fail(const char* why) { printf("INVALID: %s\n", why); emitPoints(0); exit(0); }

int main(int argc, char** argv) {
    if (argc < 3) { printf("usage\n"); emitPoints(0); return 0; }
    TokReader in(argv[1]);
    long long T;
    if (!in.ok || !in.readInt(T) || T < 1) { printf("bad input file\n"); emitPoints(0); return 1; }
    TokReader out(argv[2]);
    if (!out.ok) fail("cannot open output");
    double total = 0;
    for (long long sc = 0; sc < T; sc++) {
        long long N, M;
        if (!in.readInt(N) || !in.readInt(M)) { printf("bad input file\n"); emitPoints(0); return 1; }
        std::vector<std::vector<char>> adj(N + 1, std::vector<char>(N + 1, 0));
        std::vector<std::pair<int,int>> edges;
        for (long long i = 0; i < M; i++) {
            long long a, b; in.readInt(a); in.readInt(b);
            adj[a][b] = adj[b][a] = 1; edges.push_back({(int)a, (int)b});
        }
        long long K;
        if (!out.readInt(K)) fail("cannot read K");
        if (K < 1 || K > 240) fail("K out of range [1,240]");
        for (long long i = 0; i < K; i++) {
            long long q;
            if (!out.readInt(q)) fail("cannot read row length line");
            if (q != K) fail("row length differs from K");
        }
        std::vector<std::vector<int>> C(K, std::vector<int>(K));
        for (long long i = 0; i < K; i++)
            for (long long j = 0; j < K; j++) {
                long long c;
                if (!out.readInt(c)) fail("cannot read grid cell");
                if (c < 1 || c > N) fail("color out of range");
                C[i][j] = (int)c;
            }
        std::vector<char> present(N + 1, 0);
        std::vector<std::vector<char>> seen(N + 1, std::vector<char>(N + 1, 0));
        for (long long i = 0; i < K; i++)
            for (long long j = 0; j < K; j++) {
                int c = C[i][j]; present[c] = 1;
                if (i + 1 < K) {
                    int d = C[i + 1][j];
                    if (d != c) { if (!adj[c][d]) fail("adjacent cells with non-adjacent countries"); seen[c][d] = seen[d][c] = 1; }
                }
                if (j + 1 < K) {
                    int d = C[i][j + 1];
                    if (d != c) { if (!adj[c][d]) fail("adjacent cells with non-adjacent countries"); seen[c][d] = seen[d][c] = 1; }
                }
            }
        for (int c = 1; c <= N; c++) if (!present[c]) fail("some country missing");
        for (auto& e : edges) if (!seen[e.first][e.second]) fail("some required adjacency missing");
        double x = (double)K, a = 1.5 * (double)N;
        double Lx = 60.0 * std::max(0.0, (6.0 - x / (double)N) / 4.5);
        double P = scoreMinimize(x, a, Lx);
        printf("scenario %lld: N=%lld K=%lld points=%.6f\n", sc + 1, N, K, P);
        total += P;
    }
    if (!out.atEndOnlyWs()) fail("extra output after answer");
    emitPoints(total / (double)T);
    return 0;
}
