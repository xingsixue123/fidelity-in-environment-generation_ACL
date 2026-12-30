// Checker for problem 6 (World Map, IOI-style create_map via the sample-grader output format).
#include <bits/stdc++.h>
#include "common.h"
using namespace std;

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <in> <out> [ref]");
    Reader in, out;
    if (!in.open(argv[1])) finish(0, "cannot open input");
    if (!out.open(argv[2])) reject("cannot open output");
    string t;
    long long T;
    if (!in.token(t) || !parse_ll(t, T) || T < 1 || T > 1000) finish(0, "bad input T");
    double total = 0;
    string summary;
    for (long long sc = 0; sc < T; sc++) {
        long long N, M;
        in.token(t); parse_ll(t, N); in.token(t); parse_ll(t, M);
        if (N < 1 || N > 1000 || M < 0) finish(0, "bad input N/M");
        vector<vector<char>> adj(N + 1, vector<char>(N + 1, 0));
        vector<pair<int,int>> E;
        for (long long i = 0; i < M; i++) {
            long long a = 0, b = 0; in.token(t); parse_ll(t, a); in.token(t); parse_ll(t, b);
            if (a < 1 || b < 1 || a > N || b > N) finish(0, "bad input edge");
            adj[a][b] = adj[b][a] = 1;
            E.push_back({(int)a, (int)b});
        }
        string pre = (T > 1 ? "scenario " + to_string(sc + 1) + ": " : string());
        long long K = read_int(out, 1, 240, "P (map size K)");
        for (long long i = 0; i < K; i++) {
            long long qi = read_int(out, 0, 1000000, "Q[i] (row length)");
            if (qi != K) reject(pre + "row " + to_string(i) + " has length " + to_string(qi) + ", map must be K x K");
        }
        vector<vector<int>> C(K, vector<int>(K));
        vector<char> present(N + 1, 0);
        for (long long i = 0; i < K; i++)
            for (long long j = 0; j < K; j++) {
                C[i][j] = (int)read_int(out, 1, N, "cell color");
                present[C[i][j]] = 1;
            }
        for (int c = 1; c <= N; c++)
            if (!present[c]) reject(pre + "color " + to_string(c) + " does not appear on the map");
        vector<vector<char>> seen(N + 1, vector<char>(N + 1, 0));
        for (long long i = 0; i < K; i++)
            for (long long j = 0; j < K; j++) {
                int c = C[i][j];
                if (j + 1 < K) {
                    int d = C[i][j + 1];
                    if (c != d) {
                        if (!adj[c][d]) reject(pre + "cells (" + to_string(i) + "," + to_string(j) + ") and (" + to_string(i) + "," + to_string(j + 1) + ") touch but countries " + to_string(c) + "," + to_string(d) + " are not adjacent");
                        seen[c][d] = seen[d][c] = 1;
                    }
                }
                if (i + 1 < K) {
                    int d = C[i + 1][j];
                    if (c != d) {
                        if (!adj[c][d]) reject(pre + "cells (" + to_string(i) + "," + to_string(j) + ") and (" + to_string(i + 1) + "," + to_string(j) + ") touch but countries " + to_string(c) + "," + to_string(d) + " are not adjacent");
                        seen[c][d] = seen[d][c] = 1;
                    }
                }
            }
        for (auto& e : E)
            if (!seen[e.first][e.second]) reject(pre + "adjacent countries " + to_string(e.first) + "," + to_string(e.second) + " never touch on the map");
        double low = 60.0 * max(0.0, (6.0 - (double)K / N) / 4.5);
        double P = band_points(low, 1.5 * N / (double)K);
        total += P;
        summary += (summary.empty() ? "" : " ") + string("K=") + to_string(K) + ",N=" + to_string(N);
    }
    string msg = "OK " + summary;
    finish(total / T, msg.c_str());
}
