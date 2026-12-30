// Checker for problem 210 (fighter scheduling simulation, blue side).
#include <bits/stdc++.h>
#include "tokreader.h"
using namespace std;

struct Fighter { int x, y; long long G, C, fuel, mis; int movedFrame; };

// split a line into at most 8 tokens; returns -1 if more
static int splitTok(const string& s, string* out, int maxTok) {
    int k = 0; size_t i = 0, L = s.size();
    while (i < L) {
        while (i < L && (s[i] == ' ' || s[i] == '\t' || s[i] == '\r' || s[i] == '\v' || s[i] == '\f')) i++;
        if (i >= L) break;
        size_t j = i; while (j < L && !(s[j] == ' ' || s[j] == '\t' || s[j] == '\r' || s[j] == '\v' || s[j] == '\f')) j++;
        if (k >= maxTok) return -1;
        out[k++] = s.substr(i, j - i); i = j;
    }
    return k;
}
static bool parseInt(const string& t, long long& v) {
    if (t.empty() || t.size() > 18) return false;
    size_t i = 0; bool neg = false;
    if (t[0] == '-' || t[0] == '+') { neg = t[0] == '-'; i = 1; if (t.size() == 1) return false; }
    long long x = 0;
    for (; i < t.size(); i++) { if (t[i] < '0' || t[i] > '9') return false; x = x * 10 + (t[i] - '0'); }
    v = neg ? -x : x; return true;
}

int main(int argc, char** argv) {
    if (argc < 3) emit_points(0);
    ifstream in(argv[1]);
    if (!in) emit_points(0);
    int n, m; in >> n >> m;
    vector<string> grid(n);
    for (int i = 0; i < n; i++) in >> grid[i];
    vector<int> blueAt(n * m, -1), redAt(n * m, -1);
    int nb; in >> nb;
    vector<long long> bg(nb), bc(nb);
    for (int i = 0; i < nb; i++) {
        int x, y; long long g, c, d, v; in >> x >> y >> g >> c >> d >> v;
        bg[i] = g; bc[i] = c;
        if (x >= 0 && x < n && y >= 0 && y < m) blueAt[x * m + y] = i;
    }
    int nr; in >> nr;
    vector<long long> rd(nr), rv(nr), rrecv(nr, 0);
    vector<char> rdead(nr, 0);
    long long W = 0;
    for (int i = 0; i < nr; i++) {
        int x, y; long long g, c, d, v; in >> x >> y >> g >> c >> d >> v;
        rd[i] = d; rv[i] = v; W += v;
        if (x >= 0 && x < n && y >= 0 && y < m) redAt[x * m + y] = i;
    }
    int k; in >> k;
    vector<Fighter> F(k);
    for (int i = 0; i < k; i++) { in >> F[i].x >> F[i].y >> F[i].G >> F[i].C; F[i].fuel = F[i].mis = 0; F[i].movedFrame = -1; }
    if (!in) emit_points(0);

    const int DX[4] = {-1, 1, 0, 0}, DY[4] = {0, 0, -1, 1};
    const int MAXF = 15000;
    TokReader R(argv[2]);
    string line, tok[8];
    int frame = 0;
    while (frame < MAXF) {
        bool tl;
        if (!R.line(line, 512, &tl)) break;
        if (tl) continue;  // absurdly long line: malformed, ignored
        int nt = splitTok(line, tok, 8);
        if (nt <= 0) continue;  // empty line or too many tokens
        if (nt == 1 && tok[0] == "OK") { frame++; continue; }
        long long a[3];
        bool okp = true;
        for (int i = 1; i < nt; i++) if (!parseInt(tok[i], a[i - 1])) { okp = false; break; }
        if (!okp) continue;
        const string& c = tok[0];
        if (c == "move" && nt == 3) {
            long long id = a[0], d = a[1];
            if (id < 0 || id >= k || d < 0 || d > 3) continue;
            Fighter& f = F[id];
            if (f.movedFrame == frame) continue;  // at most one move per frame
            if (f.fuel < 1) continue;
            int nx = f.x + DX[d], ny = f.y + DY[d];
            if (nx < 0 || nx >= n || ny < 0 || ny >= m) continue;
            int r = redAt[nx * m + ny];
            if (r >= 0 && !rdead[r]) continue;
            f.x = nx; f.y = ny; f.fuel--; f.movedFrame = frame;
        } else if (c == "attack" && nt == 4) {
            long long id = a[0], d = a[1], cnt = a[2];
            if (id < 0 || id >= k || d < 0 || d > 3) continue;
            Fighter& f = F[id];
            if (cnt < 1 || cnt > f.mis) continue;
            int tx = f.x + DX[d], ty = f.y + DY[d];
            if (tx < 0 || tx >= n || ty < 0 || ty >= m) continue;
            int r = redAt[tx * m + ty];
            if (r < 0 || rdead[r]) continue;
            f.mis -= cnt; rrecv[r] += cnt;
            if (rrecv[r] >= rd[r]) rdead[r] = 1;
        } else if ((c == "fuel" || c == "missile") && nt == 3) {
            long long id = a[0], cnt = a[1];
            if (id < 0 || id >= k || cnt < 0) continue;
            Fighter& f = F[id];
            int b = blueAt[f.x * m + f.y];
            if (b < 0) continue;
            if (c == "fuel") {
                long long t = min(cnt, min(bg[b], f.G - f.fuel)); if (t < 0) t = 0;
                bg[b] -= t; f.fuel += t;
            } else {
                long long t = min(cnt, min(bc[b], f.C - f.mis)); if (t < 0) t = 0;
                bc[b] -= t; f.mis += t;
            }
        }
        // anything else: malformed/unknown, ignored
    }
    long long V = 0;
    for (int i = 0; i < nr; i++) if (rdead[i]) V += rv[i];
    if (W <= 0) emit_points(0);
    double Plow = 100.0 * (double)V / (double)W;
    if (Plow <= 60) emit_points(max(0.0, Plow));
    double a = 0.6 * (double)W;
    emit_points(min(100.0, 60.0 + log((double)V / a)));
}
