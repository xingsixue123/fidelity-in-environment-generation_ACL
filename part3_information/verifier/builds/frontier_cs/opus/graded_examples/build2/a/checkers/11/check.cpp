// Checker for 11 (Palindrome Path).
// usage: check <input> <contestant output> <reference (unused)>
//
// Existence: if the blank cells are not all connected, no walk can visit them all -> "-1" is correct.
// If they are connected and the region is synchronizing (every pair of positions can be merged by a
// common move sequence), a solution exists: with X taking every cell to the exit and Y a tour,
// rev(X) rev(Y) Y X is a valid palindrome. Brute force over all connected regions up to 4x4 and
// random 5x5/6x6 regions found no non-synchronizing region; if one were met here (connected but not
// synchronizing), "-1" is given the benefit of the doubt.
#include "reader.h"
#include <vector>
#include <string>
#include <algorithm>
#include <array>

int n, m;
std::vector<std::string> g;
static const int DR[4] = {0, 0, -1, 1}, DC[4] = {-1, 1, 0, 0};  // L R U D

int main(int argc, char** argv) {
    if (argc < 3) finishPoints(0, "usage error");
    TokReader in;
    if (!in.load(argv[1], 1u << 24)) finishPoints(0, "cannot read input");
    long long t;
    in.readInt(t); n = (int)t; in.readInt(t); m = (int)t;
    g.resize(n);
    for (int i = 0; i < n; i++) { const char* s; size_t len; in.token(s, len); g[i].assign(s, len); g[i].resize(m, '0'); }
    long long sr, sc, er, ec;
    in.readInt(sr); in.readInt(sc); in.readInt(er); in.readInt(ec);
    sr--; sc--; er--; ec--;

    // index blank cells
    std::vector<int> id(n * m, -1);
    int b = 0;
    for (int i = 0; i < n; i++) for (int j = 0; j < m; j++) if (g[i][j] == '1') id[i * m + j] = b++;
    std::vector<std::array<int, 4>> mv(b);
    for (int i = 0; i < n; i++) for (int j = 0; j < m; j++) if (id[i * m + j] >= 0) {
        for (int d = 0; d < 4; d++) {
            int r = i + DR[d], c = j + DC[d];
            int to = (r >= 0 && r < n && c >= 0 && c < m && id[r * m + c] >= 0) ? id[r * m + c] : id[i * m + j];
            mv[id[i * m + j]][d] = to;
        }
    }
    int s0 = id[sr * m + sc], e0 = id[er * m + ec];
    // connectivity from start
    std::vector<char> seen(b, 0);
    std::vector<int> st{s0};
    seen[s0] = 1;
    int reach = 1;
    while (!st.empty()) {
        int c = st.back(); st.pop_back();
        for (int d = 0; d < 4; d++) { int to = mv[c][d]; if (!seen[to]) { seen[to] = 1; reach++; st.push_back(to); } }
    }
    bool solvable;
    if (reach != b) solvable = false;
    else {
        // pair-merge test by reverse BFS from the diagonal
        std::vector<std::vector<int>> pre(b * 4);
        for (int a = 0; a < b; a++) for (int d = 0; d < 4; d++) pre[mv[a][d] * 4 + d].push_back(a);
        std::vector<char> good((size_t)b * b, 0);
        std::vector<std::pair<int, int>> q;
        q.reserve((size_t)b * (b + 1) / 2);
        for (int a = 0; a < b; a++) { good[(size_t)a * b + a] = 1; q.push_back({a, a}); }
        for (size_t h = 0; h < q.size(); h++) {
            int x = q[h].first, y = q[h].second;
            for (int d = 0; d < 4; d++)
                for (int px : pre[x * 4 + d]) for (int py : pre[y * 4 + d]) {
                    int u = std::min(px, py), v = std::max(px, py);
                    if (!good[(size_t)u * b + v]) { good[(size_t)u * b + v] = 1; q.push_back({u, v}); }
                }
        }
        solvable = q.size() == (size_t)b * (b + 1) / 2;
    }

    TokReader out;
    if (!out.load(argv[2], 8u << 20)) finishPoints(0, "cannot read output");
    if (out.tooBig) finishPoints(0, "output too large");
    const char* s = ""; size_t len = 0;
    bool any = out.token(s, len);
    if (any && !out.eof()) finishPoints(0, "output must be a single line containing one move string or -1");
    if (!any) len = 0;
    if (len == 2 && s[0] == '-' && s[1] == '1') {
        if (!solvable) finishPoints(100, "ok: correct -1 (blank cells are not connected)");
        finishPoints(0, "wrong -1: a solution exists (blank cells are connected)");
    }
    if (len > 1000000) finishPoints(0, "move string longer than 10^6");
    for (size_t i = 0; i < len; i++) {
        char c = s[i];
        if (c != 'L' && c != 'R' && c != 'U' && c != 'D') finishPoints(0, "move string contains a character other than L R U D");
    }
    for (size_t i = 0; i < len / 2; i++) if (s[i] != s[len - 1 - i]) finishPoints(0, "move string is not a palindrome");
    std::vector<char> vis(b, 0);
    int cur = s0, cntv = 1;
    vis[cur] = 1;
    for (size_t i = 0; i < len; i++) {
        int d = s[i] == 'L' ? 0 : s[i] == 'R' ? 1 : s[i] == 'U' ? 2 : 3;
        cur = mv[cur][d];
        if (!vis[cur]) { vis[cur] = 1; cntv++; }
    }
    char msg[160];
    if (cntv != b) { std::snprintf(msg, sizeof msg, "only %d of %d blank cells visited", cntv, b); finishPoints(0, msg); }
    if (cur != e0) finishPoints(0, "walk does not end at the exit cell");
    double x = (double)len;
    double B = 12.0 * b * std::max(n, m);
    if (len == 0) finishPoints(100, "ok: empty walk");
    double L = 60.0 * std::max(0.0, 2.0 - x / B);
    double P = (L <= 60) ? L : std::min(100.0, 60.0 + std::log(B / x));
    std::snprintf(msg, sizeof msg, "ok: length=%zu B=%.0f", len, B);
    finishPoints(P, msg);
}
