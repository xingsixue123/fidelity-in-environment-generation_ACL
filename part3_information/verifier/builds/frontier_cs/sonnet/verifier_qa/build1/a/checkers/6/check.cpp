// Problem 6 (IOI World Map): K x K colouring of N countries, minimise K.
// usage: check <input> <contestant output> <reference (unused)>
// Output for each scenario: K, then the row-length line (K values, each equal to K), then K*K colours.
#include "tok.h"

int main(int argc, char** argv) {
    install_guard();
    if (argc < 3) grader_failure("usage");
    FILE* fin = fopen(argv[1], "r");
    if (!fin) grader_failure("cannot open input");
    int T;
    if (fscanf(fin, "%d", &T) != 1 || T < 1) grader_failure("bad input");
    Reader rd(argv[2]);
    if (!rd.opened()) fail("cannot open output");
    IntIn in(rd);
    double total = 0;
    string info;
    for (int sc = 0; sc < T; sc++) {
        int N, M;
        if (fscanf(fin, "%d %d", &N, &M) != 2) grader_failure("bad input scenario");
        vector<vector<char>> adj(N + 1, vector<char>(N + 1, 0));
        vector<pair<int, int>> prs(M);
        for (int i = 0; i < M; i++) {
            int A, B;
            if (fscanf(fin, "%d %d", &A, &B) != 2) grader_failure("bad input pair");
            prs[i] = {A, B};
            adj[A][B] = adj[B][A] = 1;
        }
        long long K = in.need("K");
        if (K < 1 || K > 240) fail("K must be in [1,240]");
        for (int i = 0; i < K; i++) {
            long long q = in.need("row length");
            if (q != K) fail("row length line must contain K values, each equal to K");
        }
        vector<int> g((size_t)K * K);
        vector<char> seen(N + 1, 0);
        for (long long i = 0; i < K * K; i++) {
            long long c = in.need("cell");
            if (c < 1 || c > N) fail("colour out of range [1,N]");
            g[i] = (int)c;
            seen[c] = 1;
        }
        for (int c = 1; c <= N; c++) if (!seen[c]) fail("colour " + to_string(c) + " does not appear");
        vector<vector<char>> got(N + 1, vector<char>(N + 1, 0));
        for (int i = 0; i < K; i++)
            for (int j = 0; j < K; j++) {
                int c = g[i * K + j];
                if (i + 1 < K) {
                    int d = g[(i + 1) * K + j];
                    if (c != d) { if (!adj[c][d]) fail("adjacent cells with non-adjacent colours"); got[c][d] = got[d][c] = 1; }
                }
                if (j + 1 < K) {
                    int d = g[i * K + j + 1];
                    if (c != d) { if (!adj[c][d]) fail("adjacent cells with non-adjacent colours"); got[c][d] = got[d][c] = 1; }
                }
            }
        for (auto& pr : prs) if (!got[pr.first][pr.second]) fail("adjacent pair (" + to_string(pr.first) + "," + to_string(pr.second) + ") not realised");
        double x = (double)K, a = 1.5 * N;
        double Lx = 60.0 * max(0.0, (6.0 - x / N) / 4.5), P;
        if (Lx <= 60.0) P = Lx;
        else P = min(100.0, 60.0 + log(a / x));
        total += P;
        info += (sc ? " " : "") + string("N=") + to_string(N) + ",K=" + to_string(K);
    }
    if (!rd.only_ws_left()) fail("extra output after the answer");
    fclose(fin);
    finish(total / T, "ok: " + info);
}
