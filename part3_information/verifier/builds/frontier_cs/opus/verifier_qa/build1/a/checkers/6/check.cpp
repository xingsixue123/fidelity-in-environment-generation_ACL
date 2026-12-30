// Checker for problem 6 (world map).
// Output (sample-grader format, whitespace-free layout): K, then K row lengths (each must equal K),
// then the K x K grid of colours in [1, N]. 1 <= K <= 240. No extra output.
#include "checklib.h"
#include <algorithm>
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 3) grader_fail("usage: check <input> <output> [ref]");
    check_output_size(argv[2]);
    FILE* fin = fopen(argv[1], "r");
    if (!fin) grader_fail("cannot open input");
    int T, N, M;
    if (fscanf(fin, "%d", &T) != 1 || T != 1) grader_fail("input must contain exactly one scenario");
    if (fscanf(fin, "%d %d", &N, &M) != 2 || N < 1 || N > 40 || M < 0) grader_fail("bad input");
    std::vector<std::vector<char>> adj(N + 1, std::vector<char>(N + 1, 0));
    std::vector<std::pair<int, int>> pairs;
    for (int i = 0; i < M; ++i) {
        int a, b;
        if (fscanf(fin, "%d %d", &a, &b) != 2 || a < 1 || b > N || a >= b) grader_fail("bad input");
        adj[a][b] = adj[b][a] = 1;
        pairs.push_back({a, b});
    }
    fclose(fin);

    TokenReader tr(argv[2]);
    if (!tr.ok()) invalid("cannot open output");
    std::string tok;
    long long K;
    if (!tr.next(tok) || tr.lastTooLong() || !parse_int(tok, 1, 240, K))
        invalid("first token must be K with 1 <= K <= 240");
    for (long long i = 0; i < K; ++i) {
        long long q;
        if (!tr.next(tok) || tr.lastTooLong() || !parse_int(tok, 0, (long long)4e18, q))
            invalid("row-length line: expected " + std::to_string(K) + " integers");
        if (q != K) invalid("row " + std::to_string(i) + " has length " + std::to_string(q) + " != K");
    }
    std::vector<std::vector<int>> C(K, std::vector<int>(K));
    for (long long i = 0; i < K; ++i)
        for (long long j = 0; j < K; ++j) {
            long long c;
            if (!tr.next(tok) || tr.lastTooLong() || !parse_int(tok, 1, N, c))
                invalid("cell (" + std::to_string(i) + "," + std::to_string(j) + "): expected a colour in [1,N]");
            C[i][j] = (int)c;
        }
    if (!tr.onlyWhitespaceLeft()) invalid("extra output after the map");

    std::vector<char> seen(N + 1, 0);
    std::vector<std::vector<char>> got(N + 1, std::vector<char>(N + 1, 0));
    for (int i = 0; i < K; ++i)
        for (int j = 0; j < K; ++j) {
            int c = C[i][j];
            seen[c] = 1;
            const int di[2] = {0, 1}, dj[2] = {1, 0};
            for (int d = 0; d < 2; ++d) {
                int ni = i + di[d], nj = j + dj[d];
                if (ni >= K || nj >= K) continue;
                int e = C[ni][nj];
                if (e == c) continue;
                if (!adj[c][e])
                    invalid("cells (" + std::to_string(i) + "," + std::to_string(j) + ") and (" +
                            std::to_string(ni) + "," + std::to_string(nj) + ") have non-adjacent colours " +
                            std::to_string(c) + " and " + std::to_string(e));
                got[c][e] = got[e][c] = 1;
            }
        }
    for (int c = 1; c <= N; ++c)
        if (!seen[c]) invalid("colour " + std::to_string(c) + " does not appear");
    for (auto& p : pairs)
        if (!got[p.first][p.second])
            invalid("adjacent countries " + std::to_string(p.first) + " and " + std::to_string(p.second) +
                    " never touch");

    double x = (double)K;
    double Lx = 60.0 * std::max(0.0, (6.0 - x / N) / 4.5);
    char msg[128];
    snprintf(msg, sizeof msg, "OK K=%lld N=%d", K, N);
    finish(score_min(x, 1.5 * N, Lx), msg);
}
