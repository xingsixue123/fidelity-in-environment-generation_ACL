// Checker for problem 6 (World Map). Output format = sample grader format, for each scenario:
//   P / Q[0..P-1] / (blank line) / P rows of colours.
#include "ckio.h"
#include <vector>
#include <algorithm>

int main(int argc, char** argv) {
    if (argc < 3) fail("usage: check in out [ref]");
    Reader in(argv[1]);
    Reader out(argv[2]);
    if (!out.ok()) fail("cannot open output");
    long long T;
    if (!in.read_int(T, 1, 1000000)) fail("bad input file");
    double sum = 0;
    for (long long sc = 0; sc < T; sc++) {
        long long N, M;
        if (!in.read_int(N, 1, 1000) || !in.read_int(M, 0, 1000000)) fail("bad input file");
        std::vector<std::vector<char>> adj(N + 1, std::vector<char>(N + 1, 0)), seen = adj;
        std::vector<std::pair<int, int>> E;
        for (long long i = 0; i < M; i++) {
            long long a, b;
            if (!in.read_int(a, 1, N) || !in.read_int(b, 1, N)) fail("bad input file");
            adj[a][b] = adj[b][a] = 1;
            E.push_back({(int)a, (int)b});
        }
        long long K;
        if (!out.read_int(K, 1, 240)) fail("scenario %lld: map size P must be an integer in [1, 240]", sc + 1);
        for (long long i = 0; i < K; i++) {
            long long q;
            if (!out.read_int(q, 0, 1000000)) fail("scenario %lld: malformed row length Q[%lld]", sc + 1, i);
            if (q != K) fail("scenario %lld: row %lld has length %lld, the map must be K x K with K=%lld", sc + 1, i, q, K);
        }
        std::vector<std::vector<int>> C(K, std::vector<int>(K));
        std::vector<char> used(N + 1, 0);
        for (long long i = 0; i < K; i++)
            for (long long j = 0; j < K; j++) {
                long long c;
                if (!out.read_int(c, 1, N)) fail("scenario %lld: cell (%lld,%lld) must be a colour in [1, N=%lld]", sc + 1, i, j, N);
                C[i][j] = (int)c;
                used[c] = 1;
            }
        for (int c = 1; c <= N; c++)
            if (!used[c]) fail("scenario %lld: colour %d does not appear", sc + 1, c);
        for (long long i = 0; i < K; i++)
            for (long long j = 0; j < K; j++) {
                int u = C[i][j];
                if (j + 1 < K) {
                    int v = C[i][j + 1];
                    if (u != v) {
                        if (!adj[u][v]) fail("scenario %lld: cells (%lld,%lld),(%lld,%lld) have non-adjacent colours %d,%d", sc + 1, i, j, i, j + 1, u, v);
                        seen[u][v] = seen[v][u] = 1;
                    }
                }
                if (i + 1 < K) {
                    int v = C[i + 1][j];
                    if (u != v) {
                        if (!adj[u][v]) fail("scenario %lld: cells (%lld,%lld),(%lld,%lld) have non-adjacent colours %d,%d", sc + 1, i, j, i + 1, j, u, v);
                        seen[u][v] = seen[v][u] = 1;
                    }
                }
            }
        for (auto& e : E)
            if (!seen[e.first][e.second]) fail("scenario %lld: adjacency (%d,%d) is not realised on the map", sc + 1, e.first, e.second);
        double x = (double)K, n = (double)N;
        double low = 60.0 * std::max(0.0, (6.0 - x / n) / 4.5);
        double pts = log_band(low, 1.5 * n / x);
        note("scenario %lld OK: N=%lld K=%lld points=%.6f", sc + 1, N, K, pts);
        sum += pts;
    }
    if (!out.at_eof()) fail("extra data after the last scenario");
    finish(sum / (double)T);
}
