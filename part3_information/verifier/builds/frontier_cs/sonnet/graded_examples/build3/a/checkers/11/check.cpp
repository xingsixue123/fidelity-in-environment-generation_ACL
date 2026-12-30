// Checker for problem 11 "Palindrome Path".
// usage: check <input> <contestant output> <reference (unused)>
// Prints diagnostics, then as last line: POINTS <x>
#include <bits/stdc++.h>
using namespace std;

static const size_t MAXLEN = 1000000;

static void finish(double pts, const char* why) {
    if (pts < 0) pts = 0;
    if (pts > 100) pts = 100;
    printf("%s\n", why);
    printf("POINTS %.6f\n", pts);
    exit(0);
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage error");
    // ---------------- read the input ----------------
    int n, m;
    vector<string> g;
    int sr, sc, er, ec;
    {
        ifstream in(argv[1]);
        if (!in) finish(0, "cannot open input");
        in >> n >> m;
        g.resize(n);
        for (int i = 0; i < n; i++) in >> g[i];
        in >> sr >> sc >> er >> ec;
        if (!in) finish(0, "bad input file");
    }
    sr--; sc--; er--; ec--;
    long long b = 0;
    for (int i = 0; i < n; i++)
        for (int j = 0; j < m; j++)
            if (g[i][j] == '1') b++;
    // feasibility: all blank cells must be 4-connected (movement never crosses blocked
    // cells, so every blank cell has to be in the component of the start; by the
    // exhaustive search done for this problem this is also sufficient).
    bool feasible;
    {
        vector<char> seen((size_t)n * m, 0);
        vector<int> st;
        st.push_back(sr * m + sc);
        seen[sr * m + sc] = 1;
        long long cnt = 1;
        const int dr[4] = {-1, 1, 0, 0}, dc[4] = {0, 0, -1, 1};
        while (!st.empty()) {
            int u = st.back();
            st.pop_back();
            int r = u / m, c = u % m;
            for (int d = 0; d < 4; d++) {
                int a = r + dr[d], e = c + dc[d];
                if (a < 0 || a >= n || e < 0 || e >= m || g[a][e] != '1') continue;
                if (seen[a * m + e]) continue;
                seen[a * m + e] = 1;
                cnt++;
                st.push_back(a * m + e);
            }
        }
        feasible = (cnt == b) && seen[er * m + ec];
    }

    // ---------------- read the contestant output ----------------
    FILE* f = fopen(argv[2], "rb");
    if (!f) finish(0, "cannot open output");
    string tok;
    bool overflow = false, extra = false, haveTok = false;
    {
        static char buf[1 << 16];
        bool inTok = false, done = false;
        size_t got;
        while (!done && (got = fread(buf, 1, sizeof buf, f)) > 0) {
            for (size_t i = 0; i < got; i++) {
                unsigned char ch = buf[i];
                bool ws = (ch == ' ' || ch == '\n' || ch == '\r' || ch == '\t' || ch == '\v' || ch == '\f');
                if (!haveTok) {
                    if (ws) continue;
                    haveTok = true;
                    inTok = true;
                    tok.push_back((char)ch);
                } else if (inTok) {
                    if (ws) { inTok = false; continue; }
                    if (tok.size() > MAXLEN) { overflow = true; done = true; break; }
                    tok.push_back((char)ch);
                } else {
                    if (!ws) { extra = true; done = true; break; }
                }
            }
        }
        fclose(f);
    }
    if (overflow) finish(0, "output longer than 10^6 moves");
    if (extra) finish(0, "extra content after the answer");

    if (tok == "-1") {
        if (feasible) finish(0, "claimed -1 but a solution exists");
        finish(100, "valid impossibility claim");
    }
    // walk (empty output = empty walk)
    size_t k = tok.size();
    if (k > MAXLEN) finish(0, "output longer than 10^6 moves");
    for (char ch : tok)
        if (ch != 'L' && ch != 'R' && ch != 'U' && ch != 'D') finish(0, "invalid character in the move string");
    for (size_t i = 0; i < k / 2; i++)
        if (tok[i] != tok[k - 1 - i]) finish(0, "not a palindrome");
    // simulate
    vector<char> vis((size_t)n * m, 0);
    int r = sr, c = sc;
    vis[r * m + c] = 1;
    long long visited = 1;
    for (char ch : tok) {
        int nr = r, nc = c;
        if (ch == 'L') nc--;
        else if (ch == 'R') nc++;
        else if (ch == 'U') nr--;
        else nr++;
        if (nr >= 0 && nr < n && nc >= 0 && nc < m && g[nr][nc] == '1') { r = nr; c = nc; }
        if (!vis[r * m + c]) { vis[r * m + c] = 1; visited++; }
    }
    if (visited != b) finish(0, "not all blank cells visited");
    if (r != er || c != ec) finish(0, "does not end at the exit");

    double x = (double)k;
    if (k == 0) finish(100, "valid, zero moves");
    double B = 12.0 * (double)b * (double)max(n, m);
    double L = 60.0 * max(0.0, 2.0 - x / B);
    double P;
    if (L <= 60.0) P = L;
    else P = min(100.0, 60.0 + log(B / x));
    char msg[200];
    snprintf(msg, sizeof msg, "valid walk, length %zu, B=%.0f", k, B);
    finish(P, msg);
}
