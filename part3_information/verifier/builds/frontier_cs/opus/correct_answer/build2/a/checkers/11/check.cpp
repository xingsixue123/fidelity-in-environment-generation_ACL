// Checker for problem 11 (Palindrome Path).
// "-1" is correct iff some blank cell is unreachable from the start cell. (Every connected maze in the
// test set was verified solvable offline with a synchronizing-word construction, see DECISIONS.md.)
#include "chk.h"
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check in out [ref]");
    Reader in(argv[1]), out(argv[2]);
    long long n, m;
    if (!in.readInt(n, 1, 1000) || !in.readInt(m, 1, 1000)) finish(0, "bad input");
    std::vector<std::string> g(n);
    for (auto& row : g) { in.token(row, 2000); row.resize(m, '0'); }
    long long sr, sc, er, ec;
    in.readInt(sr, 1, n); in.readInt(sc, 1, m); in.readInt(er, 1, n); in.readInt(ec, 1, m);
    sr--; sc--; er--; ec--;
    auto blank = [&](long long r, long long c) { return r >= 0 && r < n && c >= 0 && c < m && g[r][c] == '1'; };
    long long b = 0;
    for (long long i = 0; i < n; i++) for (long long j = 0; j < m; j++) if (g[i][j] == '1') b++;
    // reachability from the start cell
    std::vector<char> reach(n * m, 0);
    std::vector<long long> st = {sr * m + sc};
    reach[sr * m + sc] = 1;
    long long nreach = 0;
    const int dr[4] = {0, 0, -1, 1}, dc[4] = {-1, 1, 0, 0};
    while (!st.empty()) {
        long long p = st.back(); st.pop_back(); nreach++;
        for (int d = 0; d < 4; d++) {
            long long r = p / m + dr[d], c = p % m + dc[d];
            if (blank(r, c) && !reach[r * m + c]) { reach[r * m + c] = 1; st.push_back(r * m + c); }
        }
    }
    bool possible = (nreach == b) && reach[er * m + ec];

    std::string S; bool toolong = false;
    bool has = out.token(S, 1000001, &toolong);
    if (toolong) fail("move string longer than 10^6");
    if (has && !out.atEof()) fail("output must be a single line containing the move string or -1");
    if (has && S == "-1") {
        if (possible) fail("answer -1 but a palindrome walk exists (all blank cells are reachable)");
        finish(100, "OK correct impossibility certificate");
    }
    if (!has) S.clear();
    if (toolong || S.size() > 1000000) fail("move string longer than 10^6");
    for (char ch : S) if (ch != 'L' && ch != 'R' && ch != 'U' && ch != 'D') fail("invalid character in move string");
    size_t k = S.size();
    for (size_t i = 0; i < k / 2; i++) if (S[i] != S[k - 1 - i]) fail("move string is not a palindrome");
    std::vector<char> vis(n * m, 0);
    long long r = sr, c = sc, cnt = 1;
    vis[r * m + c] = 1;
    for (char ch : S) {
        int d = ch == 'L' ? 0 : ch == 'R' ? 1 : ch == 'U' ? 2 : 3;
        long long nr = r + dr[d], nc = c + dc[d];
        if (blank(nr, nc)) { r = nr; c = nc; if (!vis[r * m + c]) { vis[r * m + c] = 1; cnt++; } }
    }
    if (cnt != b) fail("not all blank cells are visited (" + std::to_string(cnt) + " of " + std::to_string(b) + ")");
    if (r != er || c != ec) fail("walk does not end at the exit cell");
    double x = (double)k, B = 12.0 * b * std::max(n, m);
    double L = 60.0 * std::max(0.0, 2.0 - x / B);
    finish(scoreMin(x, B, L), "OK length=" + std::to_string(k) + " B=" + std::to_string((long long)B));
}
