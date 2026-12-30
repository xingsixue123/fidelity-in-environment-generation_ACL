// Checker for 11 "Palindrome Path": validate the palindromic walk (or the "-1" impossibility claim) and score by length.
// Reference file (optional): a single word POSSIBLE / IMPOSSIBLE stating whether a valid palindromic walk exists.
// Without a reference file, impossibility is decided by connectivity (blank cells not all reachable from the start, or
// exit unreachable); the shipped reference files were produced by an exhaustive-enough constructive solver.
#include "ck.h"

int main(int argc, char** argv) {
    if (argc < 3) fail("usage");
    int n, m, sr, sc, er, ec;
    vector<string> g;
    {
        string in;
        if (!readFile(argv[1], in, 1 << 20)) fail("cannot read input");
        Tok t(in);
        long long a, b, c, d, e, f;
        if (!t.nextInt(a) || !t.nextInt(b) || a < 1 || b < 1 || a > 1000 || b > 1000) fail("bad input");
        n = (int)a; m = (int)b; g.resize(n);
        for (auto& r : g) if (!t.nextWord(r) || (int)r.size() != m) fail("bad input");
        if (!t.nextInt(c) || !t.nextInt(d) || !t.nextInt(e) || !t.nextInt(f)) fail("bad input");
        sr = (int)c - 1; sc = (int)d - 1; er = (int)e - 1; ec = (int)f - 1;
    }
    auto blank = [&](int r, int c) { return r >= 0 && r < n && c >= 0 && c < m && g[r][c] == '1'; };
    int total = 0;
    for (auto& r : g) total += (int)count(r.begin(), r.end(), '1');
    // connectivity
    bool connected;
    {
        vector<char> seen((size_t)n * m, 0); vector<int> q; q.push_back(sr * m + sc); seen[sr * m + sc] = 1;
        for (size_t i = 0; i < q.size(); i++) {
            int r = q[i] / m, c = q[i] % m;
            static const int dr[4] = {1, -1, 0, 0}, dc[4] = {0, 0, 1, -1};
            for (int k = 0; k < 4; k++) { int nr = r + dr[k], nc = c + dc[k]; if (blank(nr, nc) && !seen[nr * m + nc]) { seen[nr * m + nc] = 1; q.push_back(nr * m + nc); } }
        }
        connected = ((int)q.size() == total) && seen[er * m + ec];
    }
    bool impossible = !connected;
    {
        string rf;
        if (argc >= 4 && readFile(argv[3], rf, 1 << 12)) {
            Tok t(rf); string w;
            if (t.nextWord(w)) { if (w == "IMPOSSIBLE") impossible = true; else if (w == "POSSIBLE") impossible = false; }
        }
    }
    string out;
    if (!readFile(argv[2], out, 8u << 20)) fail("output unreadable or too large");
    size_t b = 0, e = out.size();
    while (b < e && isspace((unsigned char)out[b])) b++;
    while (e > b && isspace((unsigned char)out[e - 1])) e--;
    string S = out.substr(b, e - b);
    if (S == "-1") {
        if (impossible) emit(100, "correct impossibility claim");
        fail("claimed -1 but a solution exists");
    }
    if (S.size() > 1000000) fail("sequence longer than 10^6");
    for (char ch : S) if (ch != 'L' && ch != 'R' && ch != 'U' && ch != 'D') fail("illegal character in move string");
    size_t len = S.size();
    for (size_t i = 0; i < len / 2; i++) if (S[i] != S[len - 1 - i]) fail("not a palindrome");
    vector<char> vis((size_t)n * m, 0);
    int r = sr, c = sc, nvis = 1; vis[r * m + c] = 1;
    for (char ch : S) {
        int nr = r, nc = c;
        if (ch == 'L') nc--; else if (ch == 'R') nc++; else if (ch == 'U') nr--; else nr++;
        if (blank(nr, nc)) { r = nr; c = nc; if (!vis[r * m + c]) { vis[r * m + c] = 1; nvis++; } }
    }
    if (nvis != total) fail("not all blank cells visited");
    if (r != er || c != ec) fail("does not end at the exit");
    double x = (double)len, B = 12.0 * total * max(n, m), P;
    if (len == 0) P = 100;
    else {
        double Lx = 60.0 * max(0.0, 2.0 - x / B);
        if (Lx <= 60.0) P = Lx;
        else P = min(100.0, 60.0 + log(B / x));
    }
    char msg[100]; snprintf(msg, sizeof msg, "ok len=%zu B=%.0f", len, B);
    emit(P, msg);
}
