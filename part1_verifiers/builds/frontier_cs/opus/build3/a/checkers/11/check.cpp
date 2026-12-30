// Checker for problem 11 (Palindrome Path).
// usage: check <input> <contestant output> <reference (unused)>
//
// Feasibility: a valid walk exists iff every blank cell is reachable from the
// start (necessary trivially; sufficiency was verified constructively for every
// connected test file with a pair-state solver, see DECISIONS.md).
#include "common.h"
#include <algorithm>

int main(int argc, char** argv) {
    if (argc < 3) reject("usage");
    Reader in(argv[1]);
    int n, m;
    if (!in.readInt(n, 1, 1000) || !in.readInt(m, 1, 1000)) reject("bad input");
    std::vector<std::string> g(n);
    for (int i = 0; i < n; i++) {
        if (!in.token(g[i], 2000) || (int)g[i].size() != m) reject("bad input");
    }
    int sr, sc, er, ec;
    if (!in.readInt(sr, 1, n) || !in.readInt(sc, 1, m) || !in.readInt(er, 1, n) || !in.readInt(ec, 1, m))
        reject("bad input");
    sr--; sc--; er--; ec--;
    auto blank = [&](int r, int c) { return r >= 0 && r < n && c >= 0 && c < m && g[r][c] == '1'; };
    if (!blank(sr, sc) || !blank(er, ec)) reject("bad input");
    int b = 0;
    for (int i = 0; i < n; i++)
        for (int j = 0; j < m; j++) b += (g[i][j] == '1');

    // reachability from start
    std::vector<char> seen(n * m, 0);
    std::vector<int> st;
    st.push_back(sr * m + sc);
    seen[sr * m + sc] = 1;
    int reach = 1;
    const int dr[4] = {0, 0, -1, 1}, dc[4] = {-1, 1, 0, 0};
    while (!st.empty()) {
        int p = st.back();
        st.pop_back();
        for (int d = 0; d < 4; d++) {
            int r = p / m + dr[d], c = p % m + dc[d];
            if (blank(r, c) && !seen[r * m + c]) { seen[r * m + c] = 1; reach++; st.push_back(r * m + c); }
        }
    }
    const bool feasible = (reach == b);

    // read the answer: a single token (or nothing = empty walk), then only whitespace
    Reader out(argv[2]);
    const size_t MAXLEN = 1000000;
    std::string S;
    if (out.skipWS()) {
        if (!out.token(S, MAXLEN)) reject("answer longer than 10^6 characters");
        if (out.skipWS()) reject("extra non-whitespace content after the answer");
    }
    if (S == "-1") {
        if (feasible) reject("claimed -1 but a solution exists");
        finish(100.0, "ok, correct impossibility certificate");
    }
    for (char ch : S)
        if (ch != 'L' && ch != 'R' && ch != 'U' && ch != 'D') reject("invalid character in move string");
    const size_t k = S.size();
    for (size_t i = 0; i < k / 2; i++)
        if (S[i] != S[k - 1 - i]) reject("move string is not a palindrome");
    std::vector<char> vis(n * m, 0);
    int r = sr, c = sc, cntv = 1;
    vis[r * m + c] = 1;
    for (size_t i = 0; i < k; i++) {
        int d = S[i] == 'L' ? 0 : S[i] == 'R' ? 1 : S[i] == 'U' ? 2 : 3;
        int nr = r + dr[d], nc = c + dc[d];
        if (blank(nr, nc)) {
            r = nr; c = nc;
            if (!vis[r * m + c]) { vis[r * m + c] = 1; cntv++; }
        }
    }
    if (cntv != b) reject("not all blank cells are visited");
    if (r != er || c != ec) reject("walk does not end at the exit cell");

    if (k == 0) finish(100.0, "ok, empty walk");
    double x = (double)k;
    double B = 12.0 * b * std::max(n, m);
    double L = 60.0 * std::max(0.0, 2.0 - x / B);
    double pts = logBandMin(x, B, L);
    char msg[128];
    snprintf(msg, sizeof msg, "ok, length=%zu B=%.0f", k, B);
    finish(pts, msg);
}
