// Checker for 6 "World Map" (IOI 2024). Input: T scenarios; output: for each scenario P, Q[0..P-1], then the P rows.
#include "ck.h"

int main(int argc, char** argv) {
    if (argc < 3) fail("usage");
    string in, out;
    if (!readFile(argv[1], in, 1 << 26)) fail("cannot read input");
    if (!readFile(argv[2], out, 64u << 20)) fail("output unreadable or too large");
    Tok ti(in), to(out);
    long long T;
    if (!ti.nextInt(T) || T < 1) fail("bad input");
    double total = 0;
    string msg = "";
    for (long long sc = 0; sc < T; sc++) {
        long long N, M;
        if (!ti.nextInt(N) || !ti.nextInt(M)) fail("bad input");
        vector<vector<char>> want(N + 1, vector<char>(N + 1, 0));
        for (long long i = 0; i < M; i++) {
            long long a, b;
            if (!ti.nextInt(a) || !ti.nextInt(b)) fail("bad input");
            want[a][b] = want[b][a] = 1;
        }
        long long K;
        if (!to.nextInt(K)) fail("missing K");
        if (K < 1 || K > 240) fail("K out of range [1,240]");
        for (long long i = 0; i < K; i++) {
            long long q;
            if (!to.nextInt(q)) fail("missing row length");
            if (q != K) fail("map is not square");
        }
        vector<vector<int>> C(K, vector<int>(K));
        for (long long i = 0; i < K; i++)
            for (long long j = 0; j < K; j++) {
                long long v;
                if (!to.nextInt(v)) fail("truncated map");
                if (v < 1 || v > N) fail("color out of range");
                C[i][j] = (int)v;
            }
        // every color used, every adjacent pair of different colors is allowed, every wanted pair realised
        vector<char> used(N + 1, 0);
        vector<vector<char>> got(N + 1, vector<char>(N + 1, 0));
        for (int i = 0; i < K; i++)
            for (int j = 0; j < K; j++) {
                used[C[i][j]] = 1;
                if (i + 1 < K && C[i][j] != C[i + 1][j]) {
                    if (!want[C[i][j]][C[i + 1][j]]) fail("forbidden adjacency");
                    got[C[i][j]][C[i + 1][j]] = got[C[i + 1][j]][C[i][j]] = 1;
                }
                if (j + 1 < K && C[i][j] != C[i][j + 1]) {
                    if (!want[C[i][j]][C[i][j + 1]]) fail("forbidden adjacency");
                    got[C[i][j]][C[i][j + 1]] = got[C[i][j + 1]][C[i][j]] = 1;
                }
            }
        for (int c = 1; c <= N; c++) if (!used[c]) fail("color missing");
        for (int a = 1; a <= N; a++) for (int b = a + 1; b <= N; b++) if (want[a][b] && !got[a][b]) fail("required adjacency missing");
        double x = (double)K, Nn = (double)N, P;
        double L = 60.0 * max(0.0, (6.0 - x / Nn) / 4.5);
        if (L <= 60.0) P = L;
        else P = min(100.0, 60.0 + log(1.5 * Nn / x));
        total += P;
        msg += "N=" + to_string(N) + " K=" + to_string(K) + " ";
    }
    if (!to.atEnd()) fail("trailing garbage");
    emit(total / (double)T, msg.c_str());
}
