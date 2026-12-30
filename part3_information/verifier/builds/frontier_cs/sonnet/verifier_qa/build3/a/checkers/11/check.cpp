// Checker for problem 11 (Palindrome Path).
// usage: check <input> <contestant output> <reference (unused)>
#include <bits/stdc++.h>
using namespace std;
// ---------- streaming token reader (whitespace separated, bounded) ----------
struct Reader {
    FILE* f;
    unsigned char buf[1 << 16];
    size_t pos = 0, len = 0;
    unsigned long long total = 0;
    bool over = false;  // exceeded byte cap
    unsigned long long cap = 400ull << 20;  // max bytes consumed
    explicit Reader(FILE* ff) : f(ff) {}
    int get() {
        if (pos == len) {
            if (!f) return -1;
            len = fread(buf, 1, sizeof buf, f);
            pos = 0;
            if (len == 0) return -1;
            total += len;
            if (total > cap) { over = true; len = 0; return -1; }
        }
        return buf[pos++];
    }
    int peek() {
        int c = get();
        if (c >= 0) --pos;
        return c;
    }
    static bool isws(int c) { return c == ' ' || c == '\n' || c == '\t' || c == '\r' || c == '\v' || c == '\f'; }
    // reads next token (<= maxlen chars). returns false at EOF / too long / over
    bool token(string& t, size_t maxlen = 64) {
        t.clear();
        int c;
        while ((c = get()) >= 0 && isws(c)) {}
        if (c < 0) return false;
        while (c >= 0 && !isws(c)) {
            if (t.size() >= maxlen) return false;
            t.push_back((char)c);
            c = get();
        }
        return true;
    }
    bool integer(long long& v) {
        string t;
        if (!token(t, 24)) return false;
        size_t i = 0;
        bool neg = false;
        if (t[0] == '+' || t[0] == '-') { neg = t[0] == '-'; i = 1; }
        if (i >= t.size() || t.size() - i > 18) return false;
        long long r = 0;
        for (; i < t.size(); i++) {
            if (t[i] < '0' || t[i] > '9') return false;
            r = r * 10 + (t[i] - '0');
        }
        v = neg ? -r : r;
        return true;
    }
    // true iff only whitespace remains (and the cap was not hit)
    bool cleanEnd() {
        int c;
        while ((c = get()) >= 0 && isws(c)) {}
        return c < 0 && !over;
    }
};

static void finish(double pts, const char* why) {
    if (why && *why) printf("%s\n", why);
    if (pts < 0) pts = 0;
    if (pts > 100) pts = 100;
    printf("POINTS %.6f\n", pts);
    exit(0);
}
static void gradererr(const char* msg) {
    fprintf(stderr, "GRADER ERROR: %s\n", msg);
    printf("GRADER ERROR: %s\n", msg);
    exit(3);
}


int main(int argc, char** argv) {
    if (argc < 3) gradererr("usage");
    FILE* fi = fopen(argv[1], "rb");
    if (!fi) gradererr("cannot open input");
    Reader in(fi);
    long long n, m;
    if (!in.integer(n) || !in.integer(m) || n < 1 || m < 1 || n > 1000 || m > 1000) gradererr("bad input n,m");
    vector<string> g(n);
    for (auto& r : g) if (!in.token(r, 2000) || (long long)r.size() != m) gradererr("bad input grid");
    long long sr, sc, er, ec;
    if (!in.integer(sr) || !in.integer(sc) || !in.integer(er) || !in.integer(ec)) gradererr("bad input s/e");
    sr--; sc--; er--; ec--;
    if (sr < 0 || sr >= n || sc < 0 || sc >= m || er < 0 || er >= n || ec < 0 || ec >= m) gradererr("s/e out of range");
    auto blank = [&](long long r, long long c) { return r >= 0 && r < n && c >= 0 && c < m && g[r][c] == '1'; };
    long long b = 0;
    for (auto& r : g) for (char c : r) if (c == '1') b++;
    if (!blank(sr, sc) || !blank(er, ec)) gradererr("start/exit not blank");
    // connectivity of the blank cells from the start (a disconnected maze certainly has no solution)
    bool solvable;
    {
        vector<char> seen(n * m, 0);
        vector<int> st{(int)(sr * m + sc)};
        seen[sr * m + sc] = 1;
        long long cnt = 1;
        const int DR[4] = {-1, 1, 0, 0}, DC[4] = {0, 0, -1, 1};
        while (!st.empty()) {
            int c = st.back(); st.pop_back();
            int r = c / (int)m, cc = c % (int)m;
            for (int d = 0; d < 4; d++) {
                int nr = r + DR[d], nc = cc + DC[d];
                if (blank(nr, nc) && !seen[nr * m + nc]) { seen[nr * m + nc] = 1; cnt++; st.push_back(nr * (int)m + nc); }
            }
        }
        solvable = (cnt == b) && seen[er * m + ec];
    }

    FILE* fo = fopen(argv[2], "rb");
    if (!fo) finish(0, "cannot open output");
    Reader out(fo);
    // first line = the move string
    const size_t MAXLEN = 1000000;
    string S;
    bool tooLong = false;
    int ch;
    while ((ch = out.get()) >= 0 && ch != '\n') {
        if (S.size() > MAXLEN + 1) { tooLong = true; break; }
        S.push_back((char)ch);
    }
    if (out.over) finish(0, "invalid: output too large");
    if (tooLong) finish(0, "invalid: first line too long");
    if (!S.empty() && S.back() == '\r') S.pop_back();
    if (!out.cleanEnd()) finish(0, "invalid: extra non-whitespace output after the first line (or output too large)");
    if (S == "-1") {
        if (!solvable) { printf("impossibility certificate accepted (no solution exists)\n"); finish(100, ""); }
        finish(0, "invalid: printed -1 but a solution exists");
    }
    if (S.size() > MAXLEN) finish(0, "invalid: move sequence longer than 10^6");
    size_t len = S.size();
    for (size_t i = 0; i < len / 2; i++)
        if (S[i] != S[len - 1 - i]) finish(0, "invalid: move sequence is not a palindrome");
    vector<char> vis(n * m, 0);
    long long r = sr, c = sc, nvis = 1;
    vis[r * m + c] = 1;
    for (char x : S) {
        long long nr = r, nc = c;
        if (x == 'L') nc--;
        else if (x == 'R') nc++;
        else if (x == 'U') nr--;
        else if (x == 'D') nr++;
        else continue;  // any other character is a no-op step
        if (blank(nr, nc)) {
            r = nr; c = nc;
            if (!vis[r * m + c]) { vis[r * m + c] = 1; nvis++; }
        }
    }
    if (nvis != b) finish(0, "invalid: not all blank cells are visited");
    if (r != er || c != ec) finish(0, "invalid: walk does not end at the exit");
    double B = 12.0 * (double)b * (double)max(n, m);
    double x = (double)len;
    double P;
    if (len == 0) P = 100;
    else {
        double L = 60.0 * max(0.0, 2.0 - x / B);
        P = (L <= 60.0) ? L : min(100.0, 60.0 + log(B / x));
    }
    printf("n=%lld m=%lld b=%lld len=%zu B=%.0f\n", n, m, b, len, B);
    finish(P, "");
}
