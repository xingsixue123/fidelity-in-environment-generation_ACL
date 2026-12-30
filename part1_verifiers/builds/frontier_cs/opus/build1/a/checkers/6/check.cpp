// Checker for problem 6 (World Map, IOI-style sample-grader output format).
// usage: check <input> <output> <ref>
// Output per scenario: P, then Q[0..P-1], then the P rows of the map (whitespace-separated).
#include "ckcommon.h"
#include <algorithm>
using namespace ck;

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check in out [ref]");
    Reader In(argv[1]);
    long long T;
    if (!read_ll(In, T) || T < 1) finish(0, "bad input");
    Reader R(argv[2]);
    double total = 0;
    for (long long sc = 0; sc < T; sc++) {
        long long N, M;
        if (!read_ll(In, N) || !read_ll(In, M) || N < 1 || N > 1000 || M < 0) finish(0, "bad input");
        std::vector<std::vector<char>> adj(N + 1, std::vector<char>(N + 1, 0));
        std::vector<std::pair<int,int>> pairs;
        for (long long i = 0; i < M; i++) {
            long long a, b;
            if (!read_ll(In, a) || !read_ll(In, b) || a < 1 || b < 1 || a > N || b > N) finish(0, "bad input");
            adj[a][b] = adj[b][a] = 1;
            pairs.push_back({(int)a, (int)b});
        }
        std::string tag = (T > 1) ? ("scenario " + std::to_string(sc + 1) + ": ") : "";
        long long K;
        if (!read_ll(R, K)) reject(tag + "cannot read P");
        if (K < 1 || K > 240) reject(tag + "K out of range [1, 240]");
        for (long long i = 0; i < K; i++) {
            long long q;
            if (!read_ll(R, q)) reject(tag + "cannot read Q[" + std::to_string(i) + "]");
            if (q != K) reject(tag + "map is not square (Q[" + std::to_string(i) + "] != P)");
        }
        std::vector<std::vector<int>> C(K, std::vector<int>(K));
        std::vector<char> present(N + 1, 0);
        for (long long i = 0; i < K; i++)
            for (long long j = 0; j < K; j++) {
                long long c;
                if (!read_ll(R, c)) reject(tag + "cannot read C[" + std::to_string(i) + "][" + std::to_string(j) + "]");
                if (c < 1 || c > N) reject(tag + "color out of range [1, N]");
                C[i][j] = (int)c; present[c] = 1;
            }
        for (int c = 1; c <= N; c++) if (!present[c]) reject(tag + "country " + std::to_string(c) + " does not appear");
        std::vector<std::vector<char>> seen(N + 1, std::vector<char>(N + 1, 0));
        for (int i = 0; i < K; i++)
            for (int j = 0; j < K; j++) {
                int a = C[i][j];
                for (int d = 0; d < 2; d++) {
                    int ni = i + (d == 0), nj = j + (d == 1);
                    if (ni >= K || nj >= K) continue;
                    int b = C[ni][nj];
                    if (a == b) continue;
                    if (!adj[a][b]) reject(tag + "cells colored " + std::to_string(a) + " and " + std::to_string(b) + " are adjacent but the countries are not");
                    seen[a][b] = seen[b][a] = 1;
                }
            }
        for (auto& p : pairs)
            if (!seen[p.first][p.second]) reject(tag + "adjacent countries " + std::to_string(p.first) + " and " + std::to_string(p.second) + " never touch");
        double x = (double)K, a = 1.5 * N;
        double L = 60.0 * std::max(0.0, (6.0 - x / N) / 4.5);
        double P = log_band_min(L, a, x);
        printf("%sK=%lld N=%lld reference=%.1f points=%.6f\n", tag.c_str(), K, N, a, P);
        total += P;
    }
    finish(total / T);
}
