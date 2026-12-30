// Checker for problem 210: Military Exercise (blue side).
// usage: check <input> <contestant_output> <reference(unused)>
// Simulates the contestant's per-frame commands and scores destroyed red-base value.
#include <bits/stdc++.h>
using namespace std;

static const int MAX_FRAMES = 15000;

struct Base { int x, y; long long g, c, d, v; long long recv = 0; bool destroyed = false; };
struct Fighter { int x, y; long long G, C; long long fuel = 0, mis = 0; bool moved = false; };

static void finish(double p) {
    if (!(p >= 0)) p = 0;          // also catches NaN
    if (p > 100) p = 100;
    printf("POINTS %.6f\n", p);
    exit(0);
}

// Parse a strict non-negative/negative decimal integer token; reject anything else.
static bool parseInt(const string& s, long long& out) {
    if (s.empty()) return false;
    size_t i = 0; bool neg = false;
    if (s[0] == '-' || s[0] == '+') { neg = s[0] == '-'; i = 1; }
    if (i >= s.size()) return false;
    while (i + 1 < s.size() && s[i] == '0') i++;   // leading zeros
    if (s.size() - i > 17) return false;           // absurdly large: reject
    long long v = 0;
    for (; i < s.size(); i++) {
        if (s[i] < '0' || s[i] > '9') return false;
        v = v * 10 + (s[i] - '0');
    }
    out = neg ? -v : v;
    return true;
}

int main(int argc, char** argv) {
    if (argc < 3) { printf("usage: check in out ref\n"); finish(0); }
    // ---------------- read input ----------------
    ifstream in(argv[1]);
    if (!in) { printf("cannot open input\n"); finish(0); }
    int n, m;
    in >> n >> m;
    vector<string> grid(n);
    for (int i = 0; i < n; i++) in >> grid[i];
    // cell -> index of blue base / red base (-1 if none)
    vector<vector<int>> blueAt(n, vector<int>(m, -1)), redAt(n, vector<int>(m, -1));
    auto readBases = [&](vector<Base>& v, vector<vector<int>>& at) {
        int N; in >> N;
        v.resize(max(N, 0));
        for (int i = 0; i < N; i++) {
            Base& b = v[i];
            in >> b.x >> b.y >> b.g >> b.c >> b.d >> b.v;
            if (b.x >= 0 && b.x < n && b.y >= 0 && b.y < m) at[b.x][b.y] = i;
        }
    };
    vector<Base> blue, red;
    readBases(blue, blueAt);
    readBases(red, redAt);
    // '#' cells that have no red-base record: treated as permanently impassable,
    // never attackable (does not occur in the official tests).
    vector<vector<char>> wall(n, vector<char>(m, 0));
    for (int i = 0; i < n; i++)
        for (int j = 0; j < m && j < (int)grid[i].size(); j++)
            if (grid[i][j] == '#' && redAt[i][j] < 0) wall[i][j] = 1;
    int k; in >> k;
    vector<Fighter> F(max(k, 0));
    for (int i = 0; i < k; i++) in >> F[i].x >> F[i].y >> F[i].G >> F[i].C;
    if (!in) { printf("input parse error\n"); finish(0); }

    long long W = 0;
    for (auto& b : red) W += b.v;

    // ---------------- simulate ----------------
    const int dx[4] = {-1, 1, 0, 0}, dy[4] = {0, 0, -1, 1};
    FILE* fo = fopen(argv[2], "rb");
    long long frames = 0, okCmds = 0, badCmds = 0;
    // A line longer than this is treated as malformed (ignored) without being stored.
    const size_t MAXLINE = 4096;

    // Process one line given as [b, e). Returns false once the frame limit is reached.
    auto processLine = [&](const char* b, const char* e) -> bool {
        const char* ts[6]; size_t tl[6]; int nt = 0;
        const char* q = b;
        while (q < e && nt < 6) {
            while (q < e && isspace((unsigned char)*q)) q++;
            if (q >= e) break;
            const char* st = q;
            while (q < e && !isspace((unsigned char)*q)) q++;
            ts[nt] = st; tl[nt] = q - st; nt++;
        }
        if (nt == 0) return true;                               // blank line
        auto is = [&](int i, const char* w) { size_t L = strlen(w); return tl[i] == L && memcmp(ts[i], w, L) == 0; };
        if (is(0, "OK")) {                                      // frame terminator (extra tokens ignored)
            frames++;
            for (auto& f : F) f.moved = false;
            return frames < MAX_FRAMES;
        }
        int need = is(0, "attack") ? 3 : (is(0, "move") || is(0, "fuel") || is(0, "missile")) ? 2 : -1;
        if (need < 0 || nt != need + 1) { badCmds++; return true; }
        long long a[3];
        for (int i = 0; i < need; i++)
            if (!parseInt(string(ts[i + 1], min<size_t>(tl[i + 1], 128)), a[i]) || tl[i + 1] > 128) { badCmds++; return true; }
        long long id = a[0];
        if (id < 0 || id >= k) { badCmds++; return true; }
        Fighter& f = F[id];
        if (is(0, "move")) {
            long long d = a[1];
            if (d < 0 || d > 3 || f.moved || f.fuel < 1) { badCmds++; return true; }
            int nx = f.x + dx[d], ny = f.y + dy[d];
            if (nx < 0 || nx >= n || ny < 0 || ny >= m) { badCmds++; return true; }
            int r = redAt[nx][ny];
            if (wall[nx][ny] || (r >= 0 && !red[r].destroyed)) { badCmds++; return true; }
            f.x = nx; f.y = ny; f.fuel--; f.moved = true; okCmds++;
        } else if (is(0, "attack")) {
            long long d = a[1], cnt = a[2];
            if (d < 0 || d > 3 || cnt <= 0 || cnt > f.mis) { badCmds++; return true; }
            int nx = f.x + dx[d], ny = f.y + dy[d];
            if (nx < 0 || nx >= n || ny < 0 || ny >= m) { badCmds++; return true; }
            int r = redAt[nx][ny];
            if (r < 0 || red[r].destroyed) { badCmds++; return true; }
            f.mis -= cnt;
            red[r].recv += cnt;
            if (red[r].recv >= red[r].d) red[r].destroyed = true;
            okCmds++;
        } else {  // fuel / missile: all-or-nothing transfer
            long long cnt = a[1];
            int bi = (f.x >= 0 && f.x < n && f.y >= 0 && f.y < m) ? blueAt[f.x][f.y] : -1;
            if (bi < 0 || cnt <= 0) { badCmds++; return true; }
            Base& B = blue[bi];
            if (is(0, "fuel")) {
                if (cnt > B.g || f.fuel + cnt > f.G) { badCmds++; return true; }
                B.g -= cnt; f.fuel += cnt;
            } else {
                if (cnt > B.c || f.mis + cnt > f.C) { badCmds++; return true; }
                B.c -= cnt; f.mis += cnt;
            }
            okCmds++;
        }
        return true;
    };

    if (fo) {
        const size_t CH = 1 << 22;
        vector<char> buf(CH + MAXLINE + 2);
        size_t have = 0;          // bytes of a pending (incomplete) line kept at buf[0..have)
        bool skipping = false;    // inside an over-long line: discard until newline
        bool go = true;
        while (go) {
            size_t got = fread(buf.data() + have, 1, CH, fo);
            if (got == 0) break;
            size_t tot = have + got, pos = 0;
            while (go) {
                char* nl = (char*)memchr(buf.data() + pos, '\n', tot - pos);
                if (!nl) break;
                size_t e = nl - buf.data();
                if (skipping) { skipping = false; badCmds++; }
                else if (e - pos > MAXLINE) badCmds++;
                else go = processLine(buf.data() + pos, buf.data() + e);
                pos = e + 1;
            }
            if (!go) break;
            size_t rest = tot - pos;
            if (skipping || rest > MAXLINE) { skipping = true; have = 0; }
            else { memmove(buf.data(), buf.data() + pos, rest); have = rest; }
        }
        if (go) {   // final line without trailing newline
            if (skipping) badCmds++;
            else if (have > 0) processLine(buf.data(), buf.data() + have);
        }
        fclose(fo);
    }

    long long V = 0; int nd = 0;
    for (auto& b : red) if (b.destroyed) { V += b.v; nd++; }
    printf("frames=%lld executed=%lld ignored=%lld destroyed=%d/%zu V=%lld W=%lld\n",
           frames, okCmds, badCmds, nd, red.size(), V, W);
    double P;
    if (W <= 0) P = 0;
    else {
        double low = 100.0 * (double)V / (double)W;
        if (low <= 60) P = max(0.0, low);
        else {
            double a = 0.6 * (double)W;
            P = min(100.0, 60.0 + log((double)V / a));
        }
    }
    finish(P);
}
