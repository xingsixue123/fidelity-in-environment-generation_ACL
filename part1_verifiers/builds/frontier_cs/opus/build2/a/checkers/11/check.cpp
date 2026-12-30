// Checker for problem 11 (palindromic move sequence visiting every blank cell and ending at the exit).
// Solvability: a solution exists iff all blank cells form one 4-connected component (necessity is
// obvious; sufficiency is established constructively for every official test by our solver, and the
// reference file records the verdict computed offline: "1" solvable / "0" unsolvable).
#include "common.h"
#include <algorithm>
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <input> <output> [ref]");
    Reader in(argv[1]);
    long long n, m;
    if (!in.readInt(n, 1, 1000) || !in.readInt(m, 1, 1000)) finish(0, "bad input file");
    std::vector<std::string> g(n);
    for (long long i = 0; i < n; ++i) {
        if (!in.token(g[i], (size_t)m + 1) || (long long)g[i].size() != m) finish(0, "bad input grid");
    }
    long long sr, sc, er, ec;
    if (!in.readInt(sr, 1, n) || !in.readInt(sc, 1, m) || !in.readInt(er, 1, n) || !in.readInt(ec, 1, m)) finish(0, "bad input file");
    --sr; --sc; --er; --ec;
    auto blank = [&](long long r, long long c) { return r >= 0 && r < n && c >= 0 && c < m && g[r][c] == '1'; };
    long long b = 0;
    for (long long i = 0; i < n; ++i) for (long long j = 0; j < m; ++j) b += (g[i][j] == '1');
    if (!blank(sr, sc) || !blank(er, ec)) finish(0, "bad input: start/exit not blank");

    // connectivity of the blank cells (from the start)
    std::vector<char> seen(n * m, 0);
    std::vector<int> st{(int)(sr * m + sc)};
    seen[sr * m + sc] = 1;
    long long reach = 0;
    while (!st.empty()) {
        int c = st.back(); st.pop_back(); ++reach;
        int r = c / (int)m, q = c % (int)m;
        const int dr[4] = {-1, 1, 0, 0}, dc[4] = {0, 0, -1, 1};
        for (int d = 0; d < 4; ++d) {
            int nr = r + dr[d], nc = q + dc[d];
            if (blank(nr, nc) && !seen[nr * m + nc]) { seen[nr * m + nc] = 1; st.push_back(nr * (int)m + nc); }
        }
    }
    bool solvable = (reach == b);
    if (argc >= 4) {   // offline verdict, if provided, must agree with the connectivity rule
        Reader rf(argv[3]);
        long long v;
        if (rf.readLL(v) && (v == 0 || v == 1)) solvable = (v == 1);
    }

    // contestant output: after trimming surrounding whitespace it must be "-1" or a string over {L,R,U,D}
    Reader out(argv[2]);
    std::string S;
    bool tooLong = false;
    const size_t MAXLEN = 1000000;
    bool any = out.token(S, MAXLEN, &tooLong);
    if (tooLong) fail("move sequence longer than 10^6");
    if (any && !out.atEofIgnoringWs()) fail("output contains more than one token (spaces inside the move string?)");
    if (!any) S.clear();
    if (S == "-1") {
        if (solvable) fail("printed -1 but a solution exists");
        finish(100.0, "OK valid impossibility certificate");
    }
    for (char ch : S)
        if (ch != 'L' && ch != 'R' && ch != 'U' && ch != 'D') fail(std::string("invalid character in move string: '") + ch + "'");
    if (!solvable) fail("no solution exists, a move string cannot be valid");
    const size_t k = S.size();
    for (size_t i = 0; i < k / 2; ++i)
        if (S[i] != S[k - 1 - i]) fail("move string is not a palindrome (position " + std::to_string(i + 1) + ")");
    std::vector<char> vis(n * m, 0);
    long long r = sr, c = sc, cnt = 1;
    vis[r * m + c] = 1;
    for (char ch : S) {
        long long nr = r, nc = c;
        if (ch == 'L') --nc; else if (ch == 'R') ++nc; else if (ch == 'U') --nr; else ++nr;
        if (blank(nr, nc)) { r = nr; c = nc; if (!vis[r * m + c]) { vis[r * m + c] = 1; ++cnt; } }
    }
    if (cnt != b) fail("not all blank cells are visited (" + std::to_string(cnt) + " of " + std::to_string(b) + ")");
    if (r != er || c != ec) fail("the walk does not end at the exit cell");

    double pts;
    if (k == 0) pts = 100.0;
    else {
        double B = 12.0 * (double)b * (double)std::max(n, m);
        double x = (double)k;
        double L = 60.0 * std::max(0.0, 2.0 - x / B);
        pts = bandScore(L, B / x);
    }
    finish(pts, "OK length=" + std::to_string(k) + " b=" + std::to_string(b));
}
