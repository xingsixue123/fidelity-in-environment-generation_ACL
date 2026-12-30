// Checker for problem 11 (Palindrome Path).
// usage: check <input> <contestant output> <reference (unused)>
//
// The move sequence is the first output line exactly as printed (one trailing '\r' of a CRLF line
// ending is removed).  Every character is a step; characters other than L,R,U,D are no-op steps.
// Lines after the first must be blank (whitespace only).
// "-1" is a correct answer iff some blank cell is not reachable from the start cell.  When all blank
// cells are connected a palindromic walk always exists (rev(Z) T rev(T) Z with Z a synchronising word
// ending at the exit and T a tour of all cells), so "-1" is then wrong.
#include <bits/stdc++.h>
#include "common.h"
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 3) grader_fail("usage: check <input> <output> [ref]");
    std::ifstream fin(argv[1]);
    if (!fin) grader_fail("cannot open input");
    int n, m;
    if (!(fin >> n >> m) || n < 1 || m < 1 || n > 1000 || m > 1000) grader_fail("bad input: n m");
    std::vector<std::string> g(n);
    for (auto& row : g)
        if (!(fin >> row) || (int)row.size() != m) grader_fail("bad input: grid row");
    int sr, sc, er, ec;
    if (!(fin >> sr >> sc >> er >> ec)) grader_fail("bad input: endpoints");
    sr--, sc--, er--, ec--;
    if (sr < 0 || sr >= n || sc < 0 || sc >= m || er < 0 || er >= n || ec < 0 || ec >= m) grader_fail("bad input: endpoint range");
    if (g[sr][sc] != '1' || g[er][ec] != '1') grader_fail("bad input: endpoints blocked");

    long long b = 0;
    for (auto& row : g)
        for (char ch : row) b += (ch == '1');
    // reachability from the start
    std::vector<std::vector<char>> reach(n, std::vector<char>(m, 0));
    {
        std::vector<std::pair<int, int>> st = {{sr, sc}};
        reach[sr][sc] = 1;
        while (!st.empty()) {
            auto [r, c] = st.back();
            st.pop_back();
            const int dr[4] = {0, 0, -1, 1}, dc[4] = {-1, 1, 0, 0};
            for (int d = 0; d < 4; d++) {
                int a = r + dr[d], bb = c + dc[d];
                if (a >= 0 && a < n && bb >= 0 && bb < m && g[a][bb] == '1' && !reach[a][bb]) {
                    reach[a][bb] = 1;
                    st.push_back({a, bb});
                }
            }
        }
    }
    long long reachable = 0;
    for (int i = 0; i < n; i++)
        for (int j = 0; j < m; j++) reachable += reach[i][j];
    bool solvable = (reachable == b);

    // ---- read output
    const size_t MAXLEN = 1000000;
    Reader r(argv[2], 1ULL << 30);
    if (!r.opened()) invalid("cannot open contestant output");
    std::string S;
    bool overlong = false;
    r.line(S, MAXLEN + 1, &overlong);
    if (r.too_large()) invalid("output too large");
    if (!S.empty() && S.back() == '\r') S.pop_back();
    if (overlong || S.size() > MAXLEN) invalid("move sequence longer than 10^6");
    // remaining lines must be blank
    {
        int c;
        while ((c = r.getc()) != -1) {
            if (!is_ws(c)) invalid("non-blank content after the first line");
        }
        if (r.too_large()) invalid("output too large");
    }

    if (S == "-1") {
        if (solvable) invalid("answered -1 but a palindromic walk exists (all blank cells are connected)");
        finish(100.0, "OK: correct impossibility certificate (-1)");
    }
    if (!solvable) invalid("no valid walk exists (some blank cell is unreachable), expected -1");

    size_t L = S.size();
    for (size_t i = 0; i < L / 2; i++)
        if (S[i] != S[L - 1 - i]) invalid("move sequence is not a palindrome (position " + std::to_string(i + 1) + ")");

    std::vector<std::vector<char>> vis(n, std::vector<char>(m, 0));
    int r0 = sr, c0 = sc;
    vis[r0][c0] = 1;
    long long visited = 1;
    for (size_t i = 0; i < L; i++) {
        int dr = 0, dc = 0;
        switch (S[i]) {
            case 'L': dc = -1; break;
            case 'R': dc = 1; break;
            case 'U': dr = -1; break;
            case 'D': dr = 1; break;
            default: continue;  // no-op step
        }
        int a = r0 + dr, bb = c0 + dc;
        if (a >= 0 && a < n && bb >= 0 && bb < m && g[a][bb] == '1') {
            r0 = a;
            c0 = bb;
            if (!vis[r0][c0]) {
                vis[r0][c0] = 1;
                visited++;
            }
        }
    }
    if (visited != b) invalid("not all blank cells are visited (" + std::to_string(visited) + " of " + std::to_string(b) + ")");
    if (r0 != er || c0 != ec) invalid("walk does not end at the exit cell");

    double x = (double)L;
    double B = 12.0 * (double)b * (double)std::max(n, m);
    char msg[200];
    snprintf(msg, sizeof msg, "OK: length=%zu B=%.0f", L, B);
    if (L == 0) finish(100.0, msg);
    double Lx = 60.0 * std::max(0.0, 2.0 - x / B);
    double pts = (Lx <= 60.0) ? Lx : log_band(B / x);
    finish(pts, msg);
}
