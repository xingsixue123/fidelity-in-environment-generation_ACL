// Checker for problem 11 (Palindrome Path).
// A solution exists iff every blank cell is 4-connected to the start cell (verified exhaustively
// on thousands of small grids, see DECISIONS.md); "-1" is accepted exactly in that case.
#include "common.h"
using namespace chk;

int main(int argc, char **argv) {
    if (argc < 3) finish(0, "usage: check <in> <out> [ref]");
    Reader in, out;
    if (!in.open(argv[1])) finish(0, "cannot open input");
    int n = (int)readInt(in, 1, 1000, "n"), m = (int)readInt(in, 1, 1000, "m");
    std::vector<std::string> g(n);
    for (int i = 0; i < n; i++) {
        if (!in.token(g[i], 2000) || (int)g[i].size() != m) finish(0, "bad input grid");
    }
    int sr = (int)readInt(in, 1, n, "sr") - 1, sc = (int)readInt(in, 1, m, "sc") - 1;
    int er = (int)readInt(in, 1, n, "er") - 1, ec = (int)readInt(in, 1, m, "ec") - 1;
    auto blank = [&](int r, int c) { return r >= 0 && r < n && c >= 0 && c < m && g[r][c] == '1'; };
    long long b = 0;
    for (int i = 0; i < n; i++) for (int j = 0; j < m; j++) b += g[i][j] == '1';

    // connectivity from the start
    std::vector<char> reach(n * m, 0);
    std::vector<int> st = {sr * m + sc};
    reach[sr * m + sc] = 1;
    long long nr = 1;
    const int dr[4] = {0, 0, -1, 1}, dc[4] = {-1, 1, 0, 0};
    while (!st.empty()) {
        int v = st.back(); st.pop_back();
        int r = v / m, c = v % m;
        for (int d = 0; d < 4; d++) {
            int a = r + dr[d], bb = c + dc[d];
            if (blank(a, bb) && !reach[a * m + bb]) { reach[a * m + bb] = 1; nr++; st.push_back(a * m + bb); }
        }
    }
    bool feasible = (nr == b);

    if (!out.open(argv[2])) fail("cannot open contestant output");
    const size_t MAXLEN = 1000000;
    std::string line;
    bool tooLong = false;
    if (!out.readLine(line, MAXLEN + 64, &tooLong)) line.clear();   // empty file == empty line
    if (tooLong) fail("move sequence longer than 10^6");
    if (!out.seekEof()) fail("extra non-whitespace output after the first line");
    // trim surrounding whitespace
    size_t lo = 0, hi = line.size();
    while (lo < hi && Reader::isSpace((unsigned char)line[lo])) lo++;
    while (hi > lo && Reader::isSpace((unsigned char)line[hi - 1])) hi--;
    std::string S = line.substr(lo, hi - lo);

    if (S == "-1") {
        if (feasible) fail("answered -1 but a solution exists");
        finish(100, "OK correct -1 (some blank cell is unreachable)");
    }
    if (S.size() > MAXLEN) fail("move sequence longer than 10^6");
    for (char ch : S)
        if (ch != 'L' && ch != 'R' && ch != 'U' && ch != 'D') fail(std::string("invalid character in move sequence: '") + ch + "'");
    size_t k = S.size();
    for (size_t i = 0; i < k / 2; i++)
        if (S[i] != S[k - 1 - i]) fail("move sequence is not a palindrome");
    if (!feasible) fail("no solution exists but a move sequence was printed");
    std::vector<char> vis(n * m, 0);
    int r = sr, c = sc;
    vis[r * m + c] = 1;
    long long nv = 1;
    for (char ch : S) {
        int d = ch == 'L' ? 0 : ch == 'R' ? 1 : ch == 'U' ? 2 : 3;
        int a = r + dr[d], bb = c + dc[d];
        if (blank(a, bb)) { r = a; c = bb; }
        if (!vis[r * m + c]) { vis[r * m + c] = 1; nv++; }
    }
    if (nv != b) fail("not all blank cells are visited (" + std::to_string(nv) + "/" + std::to_string(b) + ")");
    if (r != er || c != ec) fail("walk does not end at the exit cell");

    double x = (double)k;
    double B = 12.0 * b * std::max(n, m);
    double L = 60.0 * std::max(0.0, 2.0 - x / B);
    double P;
    if (k == 0) P = 100;
    else if (L <= 60) P = L;
    else P = std::min(100.0, 60 + std::log(B / x));
    finish(P, "OK length=" + std::to_string(k) + " B=" + std::to_string((long long)B));
}
