// Checker for problem 11 (palindrome move sequence visiting all blank cells, ending at the exit).
#include <bits/stdc++.h>
#include "common.h"
using namespace std;

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <in> <out> [ref]");
    Reader in, out;
    if (!in.open(argv[1])) finish(0, "cannot open input");
    if (!out.open(argv[2])) reject("cannot open output");
    string t;
    long long n, m;
    if (!in.token(t) || !parse_ll(t, n) || n < 1 || n > 1000) finish(0, "bad input n");
    if (!in.token(t) || !parse_ll(t, m) || m < 1 || m > 1000) finish(0, "bad input m");
    vector<string> g(n);
    for (int i = 0; i < n; i++) { in.token(g[i], 2000); if ((long long)g[i].size() != m) finish(0, "bad input row"); }
    long long sr, sc, er, ec;
    in.token(t); parse_ll(t, sr); in.token(t); parse_ll(t, sc); in.token(t); parse_ll(t, er); in.token(t); parse_ll(t, ec);
    sr--; sc--; er--; ec--;
    if (sr < 0 || sr >= n || sc < 0 || sc >= m || er < 0 || er >= n || ec < 0 || ec >= m) finish(0, "bad input coords");
    auto blank = [&](long long r, long long c) { return r >= 0 && r < n && c >= 0 && c < m && g[r][c] == '1'; };
    long long b = 0;
    for (int i = 0; i < n; i++) for (int j = 0; j < m; j++) b += g[i][j] == '1';

    // Feasibility: a solution exists iff every blank cell is reachable from the start (the exit is
    // blank, so it is then reachable too). Necessity is obvious; sufficiency holds by the two-walker
    // construction (verified exhaustively on small grids and constructively on every official test).
    vector<vector<char>> vis(n, vector<char>(m, 0));
    {
        deque<pair<int,int>> dq;
        dq.push_back({(int)sr, (int)sc}); vis[sr][sc] = 1;
        int dr[4] = {-1, 1, 0, 0}, dc[4] = {0, 0, -1, 1};
        while (!dq.empty()) {
            auto [r, c] = dq.front(); dq.pop_front();
            for (int d = 0; d < 4; d++) {
                int nr = r + dr[d], nc = c + dc[d];
                if (blank(nr, nc) && !vis[nr][nc]) { vis[nr][nc] = 1; dq.push_back({nr, nc}); }
            }
        }
    }
    long long reach = 0;
    for (int i = 0; i < n; i++) for (int j = 0; j < m; j++) reach += vis[i][j];
    bool possible = (reach == b) && blank(sr, sc) && blank(er, ec);

    // Output: the whole output (ignoring surrounding whitespace) must be a single token: "-1" or a
    // string over {L,R,U,D} of length <= 1e6. An empty output means the empty move sequence.
    const size_t MAXLEN = 1000000;
    string s;
    bool toolong = false;
    bool has = out.token(s, MAXLEN, &toolong);
    if (toolong) reject("move sequence longer than 10^6");
    if (has) {
        string extra;
        if (out.token(extra, 16)) reject("unexpected extra content after the answer");
    } else s.clear();

    if (s == "-1") {
        if (possible) reject("answered -1 but a valid palindrome walk exists");
        finish(100, "OK valid impossibility claim");
    }
    if (!possible) reject("printed a walk but no valid walk exists");
    for (char ch : s)
        if (ch != 'L' && ch != 'R' && ch != 'U' && ch != 'D') reject("invalid character in move sequence");
    size_t L = s.size();
    for (size_t i = 0; i < L / 2; i++)
        if (s[i] != s[L - 1 - i]) reject("move sequence is not a palindrome");
    vector<vector<char>> seen(n, vector<char>(m, 0));
    long long r = sr, c = sc, cnt = 1;
    seen[r][c] = 1;
    for (char ch : s) {
        long long nr = r, nc = c;
        if (ch == 'L') nc--; else if (ch == 'R') nc++; else if (ch == 'U') nr--; else nr++;
        if (blank(nr, nc)) { r = nr; c = nc; if (!seen[r][c]) { seen[r][c] = 1; cnt++; } }
    }
    if (cnt != b) reject("not all blank cells are visited");
    if (r != er || c != ec) reject("walk does not end at the exit cell");

    double x = (double)L;
    double Bv = 12.0 * b * max(n, m);
    double P;
    if (L == 0) P = 100;
    else P = band_points(60.0 * max(0.0, 2.0 - x / Bv), Bv / x);
    char buf[160];
    snprintf(buf, sizeof buf, "OK length=%zu B=%.0f", L, Bv);
    finish(P, buf);
}
