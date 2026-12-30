// Checker for problem 6 (World Map).  Input: T scenarios (N M, M pairs).  Output (sample-grader format) per scenario:
//   P ; Q[0..P-1] ; P rows of Q[i] colours
// usage: check <input> <output> <reference(unused)>
#include "reader.h"
using namespace std;

int main(int argc, char** argv) {
    if (argc < 3) { emit_points(0); return 0; }
    try {
        Reader in(argv[1]);
        long long T;
        if (!in.readInt(T) || T < 1 || T > 100000) { puts("bad input"); emit_points(0); return 0; }
        Reader out(argv[2], 1 << 27);
        if (!out.opened()) { puts("cannot open output"); emit_points(0); return 0; }
        double sum = 0;
        for (long long sc = 0; sc < T; sc++) {
            long long N, M;
            if (!in.readInt(N) || !in.readInt(M)) { puts("bad input"); emit_points(0); return 0; }
            vector<vector<char>> adj(N + 1, vector<char>(N + 1, 0));
            vector<pair<int, int>> edges;
            for (long long i = 0; i < M; i++) {
                long long a, b;
                if (!in.readInt(a) || !in.readInt(b)) { puts("bad input"); emit_points(0); return 0; }
                adj[a][b] = adj[b][a] = 1;
                edges.push_back({(int)a, (int)b});
            }
            long long K;
            if (!out.readInt(K)) { printf("scenario %lld: missing K\n", sc + 1); emit_points(0); return 0; }
            if (K < 1 || K > 240) { printf("scenario %lld: K=%lld out of range\n", sc + 1, K); emit_points(0); return 0; }
            for (long long i = 0; i < K; i++) {
                long long q;
                if (!out.readInt(q)) { printf("scenario %lld: truncated row lengths\n", sc + 1); emit_points(0); return 0; }
                if (q != K) { printf("scenario %lld: map is not square (row %lld has %lld cells)\n", sc + 1, i, q); emit_points(0); return 0; }
            }
            vector<vector<int>> C(K, vector<int>(K));
            vector<char> present(N + 1, 0);
            for (long long i = 0; i < K; i++)
                for (long long j = 0; j < K; j++) {
                    long long v;
                    if (!out.readInt(v)) { printf("scenario %lld: truncated map\n", sc + 1); emit_points(0); return 0; }
                    if (v < 1 || v > N) { printf("scenario %lld: colour %lld out of range\n", sc + 1, v); emit_points(0); return 0; }
                    C[i][j] = (int)v; present[v] = 1;
                }
            for (int c = 1; c <= N; c++) if (!present[c]) { printf("scenario %lld: colour %d missing\n", sc + 1, c); emit_points(0); return 0; }
            vector<vector<char>> got(N + 1, vector<char>(N + 1, 0));
            for (int i = 0; i < K; i++)
                for (int j = 0; j < K; j++) {
                    if (i + 1 < K) { int a = C[i][j], b = C[i + 1][j]; if (a != b) { if (!adj[a][b]) { printf("scenario %lld: cells of colours %d,%d adjacent but countries are not\n", sc + 1, a, b); emit_points(0); return 0; } got[a][b] = got[b][a] = 1; } }
                    if (j + 1 < K) { int a = C[i][j], b = C[i][j + 1]; if (a != b) { if (!adj[a][b]) { printf("scenario %lld: cells of colours %d,%d adjacent but countries are not\n", sc + 1, a, b); emit_points(0); return 0; } got[a][b] = got[b][a] = 1; } }
                }
            for (auto& e : edges) if (!got[e.first][e.second]) { printf("scenario %lld: adjacency (%d,%d) not realised\n", sc + 1, e.first, e.second); emit_points(0); return 0; }
            double x = (double)K, Nn = (double)N;
            double L = 60.0 * max(0.0, (6.0 - x / Nn) / 4.5), P;
            if (L <= 60) P = L; else P = min(100.0, 60 + log(1.5 * Nn / x));
            printf("scenario %lld: N=%lld K=%lld points=%.4f\n", sc + 1, N, K, P);
            sum += P;
        }
        if (!out.atEOF()) { puts("trailing garbage"); emit_points(0); return 0; }
        if (out.overflow) { puts("output too large"); emit_points(0); return 0; }
        emit_points(sum / (double)T);
    } catch (...) {
        emit_points(0);
    }
    return 0;
}
