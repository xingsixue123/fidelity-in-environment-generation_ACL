// Checker for problem 11 (palindrome move sequence visiting all blank cells, ending at the exit).
#include "ckio.h"
#include <vector>
#include <string>
#include <queue>
#include <algorithm>

int main(int argc, char** argv) {
    if (argc < 3) fail("usage: check in out [ref]");
    Reader in(argv[1]);
    long long n, m;
    if (!in.read_int(n, 1, 1000) || !in.read_int(m, 1, 1000)) fail("bad input file");
    std::vector<std::string> g(n);
    for (long long i = 0; i < n; i++)
        if (in.token(g[i], (size_t)m + 5) != 0 || (long long)g[i].size() != m) fail("bad input file (grid)");
    long long sr, sc, er, ec;
    if (!in.read_int(sr, 1, n) || !in.read_int(sc, 1, m) || !in.read_int(er, 1, n) || !in.read_int(ec, 1, m))
        fail("bad input file");
    sr--; sc--; er--; ec--;
    auto blank = [&](long long r, long long c) { return r >= 0 && r < n && c >= 0 && c < m && g[r][c] == '1'; };
    if (!blank(sr, sc) || !blank(er, ec)) fail("bad input file (start/exit not blank)");
    long long b = 0;
    for (auto& row : g) b += std::count(row.begin(), row.end(), '1');
    // Reachability from the start. A walk can only visit cells reachable from the start, so a solution
    // exists only if every blank cell is reachable; conversely every connected instance is solvable
    // (constructive solver + exhaustive search on small grids, see DECISIONS.md).
    std::vector<char> reach(n * m, 0);
    std::queue<long long> q;
    reach[sr * m + sc] = 1;
    q.push(sr * m + sc);
    long long nreach = 0;
    const int DR[4] = {-1, 1, 0, 0}, DC[4] = {0, 0, -1, 1};
    while (!q.empty()) {
        long long u = q.front(); q.pop();
        nreach++;
        for (int d = 0; d < 4; d++) {
            long long r = u / m + DR[d], c = u % m + DC[d];
            if (blank(r, c) && !reach[r * m + c]) { reach[r * m + c] = 1; q.push(r * m + c); }
        }
    }
    bool solvable = (nreach == b);

    Reader out(argv[2]);
    if (!out.ok()) fail("cannot open output");
    const size_t MAXLEN = 1000000;
    std::string S;
    int st = out.token(S, MAXLEN);
    if (st == 2) fail("move string longer than 10^6");
    if (st == 1) S.clear();  // empty output = empty move sequence
    if (!out.at_eof()) fail("output must be a single string on one line (extra data found)");
    if (S == "-1") {
        if (solvable) fail("claimed impossible, but every blank cell is reachable so a palindrome walk exists");
        note("OK correct impossibility claim");
        finish(100.0);
    }
    if (!solvable) fail("instance is impossible (some blank cell unreachable) but a move string was printed");
    size_t k = S.size();
    for (size_t i = 0; i < k; i++) {
        char ch = S[i];
        if (ch != 'L' && ch != 'R' && ch != 'U' && ch != 'D') fail("invalid character in move string at position %zu", i + 1);
        if (S[k - 1 - i] != ch) fail("move string is not a palindrome (position %zu)", i + 1);
    }
    std::vector<char> vis(n * m, 0);
    long long r = sr, c = sc, nvis = 1;
    vis[r * m + c] = 1;
    for (size_t i = 0; i < k; i++) {
        int d = S[i] == 'U' ? 0 : S[i] == 'D' ? 1 : S[i] == 'L' ? 2 : 3;
        long long nr = r + DR[d], nc = c + DC[d];
        if (blank(nr, nc)) { r = nr; c = nc; }
        if (!vis[r * m + c]) { vis[r * m + c] = 1; nvis++; }
    }
    if (nvis != b) fail("walk visits %lld of %lld blank cells", nvis, b);
    if (r != er || c != ec) fail("walk ends at (%lld,%lld), not at the exit (%lld,%lld)", r + 1, c + 1, er + 1, ec + 1);
    if (k == 0) {
        note("OK empty walk");
        finish(100.0);
    }
    double x = (double)k;
    double B = 12.0 * (double)b * (double)std::max(n, m);
    double low = 60.0 * std::max(0.0, 2.0 - x / B);
    double pts = log_band(low, B / x);
    note("OK length=%zu reference=%.0f", k, B);
    finish(pts);
}
