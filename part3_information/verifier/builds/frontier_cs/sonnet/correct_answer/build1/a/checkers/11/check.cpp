// Problem 11 (Palindrome Path): validate a palindromic move string that visits every blank cell and ends at the exit.
#include "ckcommon.h"
using namespace std;

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    Reader in;
    if (!in.open(argv[1])) finish(0, "cannot open input");
    long long n, m;
    if (!in.readInt(n) || !in.readInt(m) || n < 1 || m < 1 || n > 1000 || m > 1000) finish(0, "bad input");
    vector<string> g(n);
    for (auto& s : g) { if (!in.token(s, 2000) || (long long)s.size() != m) finish(0, "bad input"); }
    long long sr, sc, er, ec;
    if (!in.readInt(sr) || !in.readInt(sc) || !in.readInt(er) || !in.readInt(ec)) finish(0, "bad input");
    sr--; sc--; er--; ec--;
    auto blank = [&](long long r, long long c) { return r >= 0 && r < n && c >= 0 && c < m && g[r][c] == '1'; };
    if (!blank(sr, sc) || !blank(er, ec)) finish(0, "bad input (start/exit not blank)");
    long long b = 0;
    for (auto& s : g) for (char ch : s) b += (ch == '1');

    // feasibility: every blank cell must be reachable from the start (the exit is blank, hence then reachable too)
    vector<char> reach(n * m, 0);
    {
        vector<int> st; st.push_back((int)(sr * m + sc)); reach[sr * m + sc] = 1;
        long long cnt = 0;
        const int dr[4] = {-1, 1, 0, 0}, dc[4] = {0, 0, -1, 1};
        while (!st.empty()) {
            int v = st.back(); st.pop_back(); cnt++;
            int r = v / m, c = v % m;
            for (int d = 0; d < 4; d++) {
                int nr = r + dr[d], nc = c + dc[d];
                if (blank(nr, nc) && !reach[(long long)nr * m + nc]) { reach[(long long)nr * m + nc] = 1; st.push_back(nr * (int)m + nc); }
            }
        }
        if (cnt != b) {
            // infeasible instance: "-1" is the only correct answer
            Reader out;
            if (!out.open(argv[2], 1 << 20)) finish(0, "cannot open output");
            string t;
            if (out.token(t, 16) && t == "-1") {
                string t2;
                if (!out.token(t2, 16)) finish(100, "correct: impossibility certificate");
            }
            finish(0, "instance is infeasible, expected -1");
        }
    }
    // feasible instance
    Reader out;
    if (!out.open(argv[2], 4ULL << 20)) finish(0, "cannot open output");
    string s;
    {
        string t;
        bool have = out.token(t, 2000000);
        if (have) {
            string t2;
            if (out.token(t2, 16)) finish(0, "extra tokens after the move string");
            if (t == "-1") finish(0, "-1 printed but a solution exists");
            s = t;
        } else {
            out.skipWs();
            if (out.peek() != -1 || out.overflow) finish(0, "output malformed or too large");  // a token exists but is far too long
            // otherwise the output is empty: the empty move string
        }
    }
    if (out.overflow) finish(0, "output too large");
    if (s.size() > 1000000) finish(0, "move string longer than 10^6");
    for (char ch : s) if (ch != 'L' && ch != 'R' && ch != 'U' && ch != 'D') finish(0, "invalid character in move string");
    long long L = s.size();
    for (long long i = 0; i < L / 2; i++) if (s[i] != s[L - 1 - i]) finish(0, "not a palindrome");
    vector<char> vis(n * m, 0);
    long long r = sr, c = sc, visited = 1;
    vis[r * m + c] = 1;
    for (char ch : s) {
        long long nr = r, nc = c;
        if (ch == 'L') nc--; else if (ch == 'R') nc++; else if (ch == 'U') nr--; else nr++;
        if (blank(nr, nc)) { r = nr; c = nc; if (!vis[r * m + c]) { vis[r * m + c] = 1; visited++; } }
    }
    if (visited != b) finish(0, "not all blank cells are visited");
    if (r != er || c != ec) finish(0, "walk does not end at the exit");
    double P;
    if (L == 0) P = 100;
    else {
        double B = 12.0 * (double)b * (double)max(n, m);
        double x = (double)L;
        double Lx = 60.0 * max(0.0, 2.0 - x / B);
        P = logBand(Lx, B / x);
    }
    char buf[128]; snprintf(buf, sizeof buf, "ok: length=%lld", L);
    finish(P, buf);
}
