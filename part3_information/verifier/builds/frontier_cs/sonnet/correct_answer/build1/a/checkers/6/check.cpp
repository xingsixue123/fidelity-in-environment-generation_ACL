// Problem 6 (World Map, IOI 2024): construct a KxK colouring respecting country adjacency; score depends on K / N.
#include "ckcommon.h"
using namespace std;

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    Reader in;
    if (!in.open(argv[1])) finish(0, "cannot open input");
    long long T;
    if (!in.readInt(T) || T < 1 || T > 1000) finish(0, "bad input");
    struct Sc { int N; vector<pair<int,int>> pairs; };
    vector<Sc> sc(T);
    for (auto& s : sc) {
        long long N, M;
        if (!in.readInt(N) || !in.readInt(M) || N < 1 || N > 1000 || M < 0) finish(0, "bad input");
        s.N = (int)N;
        for (long long i = 0; i < M; i++) {
            long long a, b;
            if (!in.readInt(a) || !in.readInt(b)) finish(0, "bad input");
            s.pairs.push_back({(int)a, (int)b});
        }
    }
    Reader out;
    if (!out.open(argv[2], 64ULL << 20)) finish(0, "cannot open output");
    double total = 0;
    string lastMsg;
    bool dead = false;
    for (long long t = 0; t < T; t++) {
        if (dead) continue;  // an unreadable scenario invalidates everything after it
        auto& s = sc[t];
        int N = s.N;
        double pts = 0;
        string msg;
        do {
            long long P;
            if (!out.readInt(P)) { msg = "missing P"; dead = true; break; }
            if (P < 1 || P > 240) { msg = "K out of range [1,240]"; dead = true; break; }
            int K = (int)P;
            bool sq = true;
            for (int i = 0; i < K; i++) {
                long long q;
                if (!out.readInt(q)) { msg = "missing row length"; dead = true; break; }
                if (q != K) sq = false;
            }
            if (dead) break;
            if (!sq) { msg = "map is not square"; dead = true; break; }
            vector<vector<int>> C(K, vector<int>(K));
            bool bad = false;
            for (int i = 0; i < K && !dead; i++) for (int j = 0; j < K; j++) {
                long long v;
                if (!out.readInt(v)) { msg = "missing cell"; dead = true; break; }
                if (v < 1 || v > N) bad = true;
                C[i][j] = (int)v;
            }
            if (dead) break;
            if (bad) { msg = "colour out of range"; break; }
            vector<vector<char>> adj(N + 1, vector<char>(N + 1, 0)), seen(N + 1, vector<char>(N + 1, 0));
            for (auto& pr : s.pairs) if (pr.first >= 1 && pr.first <= N && pr.second >= 1 && pr.second <= N) { adj[pr.first][pr.second] = adj[pr.second][pr.first] = 1; }
            vector<char> used(N + 1, 0);
            bool ok = true;
            for (int i = 0; i < K && ok; i++) for (int j = 0; j < K; j++) {
                int c = C[i][j];
                used[c] = 1;
                if (i + 1 < K) { int d = C[i + 1][j]; if (c != d) { if (!adj[c][d]) { ok = false; msg = "adjacent cells of non-adjacent countries"; break; } seen[c][d] = seen[d][c] = 1; } }
                if (j + 1 < K) { int d = C[i][j + 1]; if (c != d) { if (!adj[c][d]) { ok = false; msg = "adjacent cells of non-adjacent countries"; break; } seen[c][d] = seen[d][c] = 1; } }
            }
            if (!ok) break;
            for (int c = 1; c <= N; c++) if (!used[c]) { ok = false; msg = "a country is missing from the map"; break; }
            if (!ok) break;
            for (auto& pr : s.pairs) if (!seen[pr.first][pr.second]) { ok = false; msg = "an adjacent pair is not realised"; break; }
            if (!ok) break;
            double x = K, n = N;
            double L = 60.0 * max(0.0, (6.0 - x / n) / 4.5);
            pts = logBand(L, 1.5 * n / x);
            char b[100]; snprintf(b, sizeof b, "ok K=%d K/N=%.3f", K, x / n);
            msg = b;
        } while (false);
        total += pts;
        lastMsg = msg;
    }
    finish(total / (double)T, lastMsg);
}
