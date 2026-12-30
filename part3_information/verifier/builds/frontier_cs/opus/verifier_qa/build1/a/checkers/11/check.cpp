// Checker for problem 11 (palindrome path).
// The move string is the first line of the output (a trailing '\r' is stripped); anything after it
// must be whitespace only. "-1" is accepted (100 points) iff the instance has no solution, which is
// the case iff the blank cells are not all connected (verified constructively for every test).
// Characters other than L/R/U/D are no-op steps that still count toward the length.
#include "checklib.h"
#include <algorithm>
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 3) grader_fail("usage: check <input> <output> [ref]");
    check_output_size(argv[2]);
    FILE* fin = fopen(argv[1], "r");
    if (!fin) grader_fail("cannot open input");
    int n, m;
    if (fscanf(fin, "%d %d", &n, &m) != 2 || n < 1 || m < 1 || n > 30 || m > 30) grader_fail("bad input");
    std::vector<std::string> g(n);
    for (int i = 0; i < n; ++i) {
        char buf[64];
        if (fscanf(fin, "%63s", buf) != 1 || (int)strlen(buf) != m) grader_fail("bad input");
        g[i] = buf;
    }
    int sr, sc, er, ec;
    if (fscanf(fin, "%d %d %d %d", &sr, &sc, &er, &ec) != 4) grader_fail("bad input");
    fclose(fin);
    --sr, --sc, --er, --ec;
    auto blank = [&](int r, int c) { return r >= 0 && r < n && c >= 0 && c < m && g[r][c] == '1'; };
    if (!blank(sr, sc) || !blank(er, ec)) grader_fail("start/exit not blank");
    int b = 0;
    for (int i = 0; i < n; ++i)
        for (int j = 0; j < m; ++j) b += g[i][j] == '1';

    // connectivity of the blank cells from the start
    std::vector<char> seen(n * m, 0);
    std::vector<int> st = {sr * m + sc};
    seen[sr * m + sc] = 1;
    int reach = 0;
    const int dr[4] = {0, 0, -1, 1}, dc[4] = {-1, 1, 0, 0};
    while (!st.empty()) {
        int u = st.back();
        st.pop_back();
        ++reach;
        for (int d = 0; d < 4; ++d) {
            int nr = u / m + dr[d], nc = u % m + dc[d];
            if (blank(nr, nc) && !seen[nr * m + nc]) { seen[nr * m + nc] = 1; st.push_back(nr * m + nc); }
        }
    }
    bool solvable = (reach == b);

    // read the first line
    const size_t MAXLEN = 1000000;
    ByteReader rd(argv[2]);
    if (!rd.ok()) invalid("cannot open output");
    std::string S;
    S.reserve(1024);
    bool tooLong = false;
    int c;
    while ((c = rd.get()) != -1 && c != '\n') {
        if (S.size() <= MAXLEN + 1) S.push_back((char)c);
        else { tooLong = true; break; }
    }
    if (!S.empty() && S.back() == '\r') S.pop_back();
    if (tooLong || S.size() > MAXLEN) invalid("move string longer than 10^6");
    while ((c = rd.get()) != -1)
        if (!is_ws(c)) invalid("non-blank content after the first line");

    if (S == "-1") {
        if (solvable) invalid("printed -1 but a solution exists");
        finish(100.0, "OK correct impossibility certificate");
    }
    if (!solvable) invalid("the instance has no solution (blank cells are disconnected)");

    size_t k = S.size();
    for (size_t i = 0; i < k / 2; ++i)
        if (S[i] != S[k - 1 - i]) invalid("move sequence is not a palindrome");
    std::vector<char> vis(n * m, 0);
    int r = sr, cc = sc, nv = 1;
    vis[r * m + cc] = 1;
    for (size_t i = 0; i < k; ++i) {
        int d = -1;
        switch (S[i]) {
            case 'L': d = 0; break;
            case 'R': d = 1; break;
            case 'U': d = 2; break;
            case 'D': d = 3; break;
            default: break;
        }
        if (d < 0) continue;
        int nr = r + dr[d], nc = cc + dc[d];
        if (blank(nr, nc)) {
            r = nr, cc = nc;
            if (!vis[r * m + cc]) { vis[r * m + cc] = 1; ++nv; }
        }
    }
    if (nv != b) invalid("not all blank cells are visited (" + std::to_string(nv) + "/" + std::to_string(b) + ")");
    if (r != er || cc != ec) invalid("walk does not end at the exit cell");

    double x = (double)k;
    double B = 12.0 * b * std::max(n, m);
    double Lx = 60.0 * std::max(0.0, 2.0 - x / B);
    char msg[128];
    snprintf(msg, sizeof msg, "OK length=%zu B=%.0f", k, B);
    finish(score_min(x, B, Lx), msg);
}
