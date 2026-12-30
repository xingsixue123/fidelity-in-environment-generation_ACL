// Problem 6: worldmap (IOI 2025 day 1).  Build a K x K colouring realising exactly the given adjacency graph.
#include "common.h"
using namespace std;

static double run(int argc, char** argv) {
    if (argc < 3) fail("usage");
    Reader in(argv[1]);
    if (!in.ok()) fail("cannot open input");
    Reader out(argv[2]);
    if (!out.ok()) fail("cannot open output");
    int T = (int)in.needLL("T");
    double total = 0;
    bool anyBad = false;
    string firstErr;
    for (int tc = 0; tc < T; tc++) {
        int N = (int)in.needLL("N"), M = (int)in.needLL("M");
        vector<vector<char>> adj(N + 1, vector<char>(N + 1, 0));
        vector<pair<int,int>> E(M);
        for (int i = 0; i < M; i++) {
            int u = (int)in.needLL("A"), v = (int)in.needLL("B");
            E[i] = {u, v};
            adj[u][v] = adj[v][u] = 1;
        }
        double sc = 0;
        try {
            long long P = out.needLL("P");
            if (P < 1 || P > 240) fail("scenario " + to_string(tc + 1) + ": K must be in [1,240]");
            for (long long i = 0; i < P; i++) {
                long long qi = out.needLL("Q[i]");
                if (qi != P) fail("scenario " + to_string(tc + 1) + ": every row must have length K");
            }
            int K = (int)P;
            vector<vector<int>> C(K, vector<int>(K));
            vector<char> seen(N + 1, 0);
            for (int i = 0; i < K; i++)
                for (int j = 0; j < K; j++) {
                    long long c = out.needLL("cell");
                    if (c < 1 || c > N) fail("scenario " + to_string(tc + 1) + ": colour out of range [1,N]");
                    C[i][j] = (int)c;
                    seen[c] = 1;
                }
            for (int c = 1; c <= N; c++)
                if (!seen[c]) fail("scenario " + to_string(tc + 1) + ": colour " + to_string(c) + " does not appear");
            vector<vector<char>> got(N + 1, vector<char>(N + 1, 0));
            for (int i = 0; i < K; i++)
                for (int j = 0; j < K; j++) {
                    if (i + 1 < K) {
                        int u = C[i][j], v = C[i + 1][j];
                        if (u != v) {
                            if (!adj[u][v]) fail("scenario " + to_string(tc + 1) + ": cells of colours " + to_string(u) + " and " + to_string(v) + " touch but the countries are not adjacent");
                            got[u][v] = got[v][u] = 1;
                        }
                    }
                    if (j + 1 < K) {
                        int u = C[i][j], v = C[i][j + 1];
                        if (u != v) {
                            if (!adj[u][v]) fail("scenario " + to_string(tc + 1) + ": cells of colours " + to_string(u) + " and " + to_string(v) + " touch but the countries are not adjacent");
                            got[u][v] = got[v][u] = 1;
                        }
                    }
                }
            for (auto& e : E)
                if (!got[e.first][e.second]) fail("scenario " + to_string(tc + 1) + ": adjacent countries " + to_string(e.first) + "," + to_string(e.second) + " never touch");
            double x = K, Nn = N;
            double L = 60.0 * max(0.0, (6.0 - x / Nn) / 4.5);
            sc = (L <= 60.0) ? L : upperBranch(1.5 * Nn, x);
        } catch (Fail& f) {
            // an invalid scenario scores 0; the stream is no longer in sync, so later scenarios score 0 too
            anyBad = true;
            if (firstErr.empty()) firstErr = f.msg;
            printf("invalid: %s\n", f.msg.c_str());
            sc = 0;
            for (int rest = tc + 1; rest < T; rest++) {}
            total += sc;
            // skip remaining scenarios (cannot resynchronise)
            break;
        }
        total += sc;
    }
    if (!anyBad && !out.atEOF()) fail("trailing garbage after the last scenario");
    return total / max(1, T);
}
int main(int argc, char** argv) { return guardedMain([&] { return run(argc, argv); }); }
