// Checker for problem 11 (Palindrome Path).
// Usage: check <input> <contestant output> <reference (unused)>
// Prints "POINTS <x>" as the last line.
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <string>
#include <vector>
#include <algorithm>
#include <fstream>
#include <sstream>

static void finish(double p, const char* msg) {
    if (!(p == p) || p < 0) p = 0;
    if (p > 100) p = 100;
    if (msg && *msg) printf("%s\n", msg);
    printf("POINTS %.6f\n", p);
    fflush(stdout);
    exit(0);
}

static const size_t MAXLEN = 1000000;  // |S| <= 10^6

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <in> <out> [ref]");

    // ---------- read the test input ----------
    int n = 0, m = 0, sr = 0, sc = 0, er = 0, ec = 0;
    std::vector<std::string> g;
    {
        std::ifstream in(argv[1]);
        if (!in || !(in >> n >> m) || n < 1 || m < 1 || n > 1000 || m > 1000) finish(0, "bad input file");
        g.resize(n);
        for (int i = 0; i < n; i++) {
            if (!(in >> g[i]) || (int)g[i].size() != m) finish(0, "bad input file (grid)");
        }
        if (!(in >> sr >> sc >> er >> ec)) finish(0, "bad input file (start/exit)");
        sr--; sc--; er--; ec--;
        if (sr < 0 || sr >= n || sc < 0 || sc >= m || er < 0 || er >= n || ec < 0 || ec >= m ||
            g[sr][sc] != '1' || g[er][ec] != '1')
            finish(0, "bad input file (start/exit not blank)");
    }
    long long b = 0;
    for (int i = 0; i < n; i++) for (int j = 0; j < m; j++) if (g[i][j] == '1') b++;

    // Existence of a solution: iff every blank cell is 4-connected to the start
    // (verified by exhaustive brute force on small grids; see DECISIONS.md).
    bool solvable;
    {
        std::vector<char> seen(n * m, 0);
        std::vector<int> st;
        st.push_back(sr * m + sc); seen[sr * m + sc] = 1;
        long long cnt = 0;
        while (!st.empty()) {
            int v = st.back(); st.pop_back(); cnt++;
            int r = v / m, c = v % m;
            const int dr[4] = {0, 0, -1, 1}, dc[4] = {-1, 1, 0, 0};
            for (int d = 0; d < 4; d++) {
                int nr = r + dr[d], nc = c + dc[d];
                if (nr < 0 || nr >= n || nc < 0 || nc >= m || g[nr][nc] != '1') continue;
                int w = nr * m + nc;
                if (!seen[w]) { seen[w] = 1; st.push_back(w); }
            }
        }
        solvable = (cnt == b);
    }

    // ---------- read the contestant output (streaming) ----------
    FILE* f = fopen(argv[2], "rb");
    if (!f) finish(0, "cannot open output");
    std::string S;
    S.reserve(1024);
    static char buf[1 << 16];
    size_t len = 0, pos = 0;
    bool eof = false;
    auto getch = [&]() -> int {
        if (pos == len) {
            if (eof) return -1;
            len = fread(buf, 1, sizeof(buf), f); pos = 0;
            if (len == 0) { eof = true; return -1; }
        }
        return (unsigned char)buf[pos++];
    };
    // First line, exactly as printed (one trailing '\r' tolerated for CRLF).
    bool tooLong = false;
    while (true) {
        int c = getch();
        if (c < 0 || c == '\n') break;
        if (S.size() > MAXLEN) { tooLong = true; break; }   // allows 1 extra char for a possible '\r'
        S.push_back((char)c);
    }
    if (tooLong) { fclose(f); finish(0, "move string longer than 10^6"); }
    if (!S.empty() && S.back() == '\r') S.pop_back();
    if (S.size() > MAXLEN) { fclose(f); finish(0, "move string longer than 10^6"); }
    // Anything after the first line must be whitespace only (blank lines tolerated).
    while (true) {
        int c = getch();
        if (c < 0) break;
        if (!(c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\v' || c == '\f')) {
            fclose(f); finish(0, "extra non-whitespace content after the move string");
        }
    }
    fclose(f);

    // ---------- impossibility claim ----------
    if (S == "-1") {
        if (solvable) finish(0, "claimed -1 but a solution exists");
        finish(100, "correct impossibility claim");
    }
    if (!solvable) finish(0, "no solution exists but a move string was printed");

    // ---------- validate the move string ----------
    size_t k = S.size();
    for (size_t i = 0; i < k / 2; i++)
        if (S[i] != S[k - 1 - i]) finish(0, "not a palindrome");

    std::vector<char> vis(n * m, 0);
    int r = sr, c = sc;
    vis[r * m + c] = 1;
    long long visited = 1;
    for (size_t i = 0; i < k; i++) {
        int nr = r, nc = c;
        switch (S[i]) {
            case 'L': nc--; break;
            case 'R': nc++; break;
            case 'U': nr--; break;
            case 'D': nr++; break;
            default: continue;   // any other character: no-op step (still counted in length)
        }
        if (nr < 0 || nr >= n || nc < 0 || nc >= m || g[nr][nc] != '1') continue;
        r = nr; c = nc;
        if (!vis[r * m + c]) { vis[r * m + c] = 1; visited++; }
    }
    if (visited != b) finish(0, "not all blank cells visited");
    if (r != er || c != ec) finish(0, "walk does not end at the exit");

    // ---------- score ----------
    double x = (double)k;
    double B = 12.0 * (double)b * (double)std::max(n, m);
    if (k == 0) finish(100, "empty walk");
    double L = 60.0 * std::max(0.0, 2.0 - x / B);
    double P;
    if (L <= 60.0) P = L;
    else P = std::min(100.0, 60.0 + std::log(B / x));
    char msg[200];
    snprintf(msg, sizeof msg, "valid walk: length=%zu B=%.0f", k, B);
    finish(P, msg);
}
