// Problem 11 (Palindrome Path): palindromic move string that visits all blank cells and ends at the exit.
// usage: check <input> <contestant output> <reference (unused)>
// Rulings: the move string is the first output line; a trailing '\r' is dropped, anything after the first line must be
// blank; every character other than L,R,U,D is a no-op step (still counts for length and palindrome).  "-1" is
// accepted (100 points) iff no solution exists, i.e. iff the blank cells are not all reachable from the start
// (verified exhaustively on ~15000 tiny grids: connected <=> solvable).
#include "tok.h"

int main(int argc, char** argv) {
    install_guard();
    if (argc < 3) grader_failure("usage");
    FILE* fin = fopen(argv[1], "r");
    if (!fin) grader_failure("cannot open input");
    int n, m;
    if (fscanf(fin, "%d %d", &n, &m) != 2) grader_failure("bad input");
    vector<string> g(n);
    char buf[256];
    for (int i = 0; i < n; i++) {
        if (fscanf(fin, "%250s", buf) != 1) grader_failure("bad grid row");
        g[i] = buf;
        if ((int)g[i].size() != m) grader_failure("bad grid row length");
    }
    int sr, sc, er, ec;
    if (fscanf(fin, "%d %d %d %d", &sr, &sc, &er, &ec) != 4) grader_failure("bad start/exit");
    fclose(fin);
    sr--; sc--; er--; ec--;
    int b = 0;
    for (auto& r : g) for (char c : r) b += (c == '1');
    auto blank = [&](int r, int c) { return r >= 0 && r < n && c >= 0 && c < m && g[r][c] == '1'; };

    // connectivity from the start
    bool connected;
    {
        vector<char> seen(n * m, 0);
        vector<int> st = {sr * m + sc};
        seen[st[0]] = 1;
        int cnt = 1;
        const int dr[4] = {0, 0, -1, 1}, dc[4] = {-1, 1, 0, 0};
        while (!st.empty()) {
            int x = st.back(); st.pop_back();
            int r = x / m, c = x % m;
            for (int d = 0; d < 4; d++) {
                int nr = r + dr[d], nc = c + dc[d];
                if (blank(nr, nc) && !seen[nr * m + nc]) { seen[nr * m + nc] = 1; cnt++; st.push_back(nr * m + nc); }
            }
        }
        connected = (cnt == b);
    }

    Reader rd(argv[2]);
    if (!rd.opened()) fail("cannot open output");
    // ---- first line ----
    string S;
    bool tooLong = false;
    int c;
    while ((c = rd.get()) != -1 && c != '\n') {
        if (S.size() <= 1000000) S.push_back((char)c);
        else tooLong = true;
    }
    if (!S.empty() && S.back() == '\r') S.pop_back();
    if (tooLong || S.size() > 1000000) fail("move string longer than 10^6");
    if (!rd.only_ws_left()) fail("extra non-blank output after the first line");

    if (S == "-1") {
        if (!connected) finish(100, "ok: -1 is correct (blank cells are not connected)");
        fail("-1 printed but a solution exists");
    }
    // ---- palindrome ----
    size_t len = S.size();
    for (size_t i = 0; i < len / 2; i++) if (S[i] != S[len - 1 - i]) fail("sequence is not a palindrome");
    // ---- simulate ----
    vector<char> vis(n * m, 0);
    int r = sr, cc = sc;
    vis[r * m + cc] = 1;
    int need = b - 1;
    for (char ch : S) {
        int nr = r, nc = cc;
        if (ch == 'L') nc--;
        else if (ch == 'R') nc++;
        else if (ch == 'U') nr--;
        else if (ch == 'D') nr++;
        else continue;
        if (blank(nr, nc)) {
            r = nr; cc = nc;
            if (!vis[r * m + cc]) { vis[r * m + cc] = 1; need--; }
        }
    }
    if (need != 0) fail("not all blank cells are visited");
    if (r != er || cc != ec) fail("does not end at the exit");

    double x = (double)len;
    double B = 12.0 * b * max(n, m), P;
    if (len == 0) P = 100;
    else {
        double Lx = 60.0 * max(0.0, 2.0 - x / B);
        if (Lx <= 60.0) P = Lx;
        else P = min(100.0, 60.0 + log(B / x));
    }
    char out[200];
    snprintf(out, sizeof out, "ok: length=%zu B=%.0f", len, B);
    finish(P, out);
}
