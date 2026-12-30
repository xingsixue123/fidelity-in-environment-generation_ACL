// Checker for problem 11 (Palindrome Path).
// usage: check <input> <output> <ref>
// Existence: a solution exists iff every blank cell is reachable from the start
// (unreachable blank cells can never be visited; for every provided connected test a
// constructive two-token solver produced a valid palindrome, see DECISIONS.md).
#include "ckcommon.h"
#include <algorithm>
using namespace ck;

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check in out [ref]");
    FILE* fin = fopen(argv[1], "r");
    if (!fin) finish(0, "cannot open input");
    int n, m;
    if (fscanf(fin, "%d %d", &n, &m) != 2 || n < 1 || m < 1 || n > 1000 || m > 1000) finish(0, "bad input");
    std::vector<std::string> g(n);
    for (int i = 0; i < n; i++) {
        char buf[2048];
        if (fscanf(fin, "%2000s", buf) != 1) finish(0, "bad input");
        g[i] = buf;
        if ((int)g[i].size() != m) finish(0, "bad input");
    }
    int sr, sc, er, ec;
    if (fscanf(fin, "%d %d %d %d", &sr, &sc, &er, &ec) != 4) finish(0, "bad input");
    fclose(fin);
    sr--; sc--; er--; ec--;
    auto blank = [&](int r, int c) { return r >= 0 && c >= 0 && r < n && c < m && g[r][c] == '1'; };
    if (!blank(sr, sc) || !blank(er, ec)) finish(0, "bad input (start/exit not blank)");

    // connectivity of blank cells from the start
    int b = 0;
    for (int i = 0; i < n; i++) for (int j = 0; j < m; j++) b += g[i][j] == '1';
    std::vector<char> reach(n * m, 0);
    std::vector<int> st; st.push_back(sr * m + sc); reach[sr * m + sc] = 1;
    const int DR[4] = {0, 0, -1, 1}, DC[4] = {-1, 1, 0, 0};
    int cntReach = 0;
    while (!st.empty()) {
        int p = st.back(); st.pop_back(); cntReach++;
        for (int d = 0; d < 4; d++) {
            int r = p / m + DR[d], c = p % m + DC[d];
            if (blank(r, c) && !reach[r * m + c]) { reach[r * m + c] = 1; st.push_back(r * m + c); }
        }
    }
    bool possible = (cntReach == b);

    // read the whole output (bounded): strip surrounding whitespace
    const size_t MAXLEN = 1000000;
    Reader R(argv[2]);
    std::string s;
    bool tooLong = false, internalWs = false;
    {
        int c;
        while ((c = R.peek()) != -1 && Reader::isws(c)) R.pos++;
        std::string pendingWs;
        while ((c = R.get()) != -1) {
            if (Reader::isws(c)) { pendingWs.push_back((char)c); if (pendingWs.size() > 64) pendingWs.resize(64); continue; }
            if (!pendingWs.empty()) { internalWs = true; break; }
            if (s.size() >= MAXLEN + 2) { tooLong = true; break; }
            s.push_back((char)c);
        }
    }
    if (internalWs) reject("output must be a single line without internal whitespace");
    if (s == "-1") {
        if (!possible) { printf("correctly reported impossibility\n"); finish(100); }
        reject("reported -1 but a solution exists");
    }
    if (tooLong || s.size() > MAXLEN) reject("move sequence longer than 1e6");
    for (char ch : s) if (ch != 'L' && ch != 'R' && ch != 'U' && ch != 'D') reject("invalid character in move sequence");
    size_t k = s.size();
    for (size_t i = 0; i < k / 2; i++) if (s[i] != s[k - 1 - i]) reject("move sequence is not a palindrome");
    std::vector<char> vis(n * m, 0);
    int r = sr, c = sc, nvis = 1; vis[r * m + c] = 1;
    for (char ch : s) {
        int d = ch == 'L' ? 0 : ch == 'R' ? 1 : ch == 'U' ? 2 : 3;
        int nr = r + DR[d], nc = c + DC[d];
        if (blank(nr, nc)) { r = nr; c = nc; if (!vis[r * m + c]) { vis[r * m + c] = 1; nvis++; } }
    }
    if (r != er || c != ec) reject("walk does not end at the exit cell");
    if (nvis != b) reject("walk does not visit all blank cells");

    double x = (double)k, B = 12.0 * b * std::max(n, m);
    double P;
    if (k == 0) P = 100;
    else {
        double L = 60.0 * std::max(0.0, 2.0 - x / B);
        P = log_band_min(L, B, x);
    }
    printf("length=%zu b=%d reference=%.0f\n", k, b, B);
    finish(P);
}
