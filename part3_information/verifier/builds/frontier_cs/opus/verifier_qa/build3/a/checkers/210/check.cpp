// Checker for problem 210 (Military Exercise, blue side): simulator.
// usage: check <input> <contestant output> <reference (unused)>
//
// Rules implemented (see DECISIONS.md):
//  * output is processed line by line; a line whose only token is "OK" ends a frame; at most 15000
//    frames; any non-whitespace after the 15000th OK makes the output invalid (0 points).
//  * commands execute immediately in output order; malformed / unknown / infeasible lines are ignored.
//  * commands after the last OK (fewer than 15000 frames) belong to that unclosed frame and execute.
//  * a fighter makes at most one successful move per frame (later moves ignored, failed moves free);
//    a move needs fuel >= 1, an in-grid target cell that is not an undestroyed red base.
//  * fuel/missile need the fighter on a blue base; 1 <= count <= base supply and <= free capacity,
//    otherwise ignored entirely (no clamping).
//  * attack needs an adjacent undestroyed red base and 1 <= count <= carried missiles; consumes count.
//  * red bases with defense 0 are destroyed from the start and never add to V (but count in W).
#include <bits/stdc++.h>
#include "common.h"
using namespace chk;

struct Blue { long long g, c; };
struct Red { long long d, v, got; bool dead; };
struct Fighter { int x, y; long long G, C, fuel, mis; bool moved; };

int main(int argc, char** argv) {
    if (argc < 3) grader_fail("usage: check <input> <output> [ref]");
    std::ifstream fin(argv[1]);
    if (!fin) grader_fail("cannot open input");
    int n, m;
    if (!(fin >> n >> m) || n < 1 || m < 1 || n > 5000 || m > 5000) grader_fail("bad input: n m");
    std::vector<std::string> grid(n);
    for (auto& row : grid)
        if (!(fin >> row) || (int)row.size() != m) grader_fail("bad input: grid row");
    std::vector<int> blueAt((size_t)n * m, -1), redAt((size_t)n * m, -1);
    int nb;
    if (!(fin >> nb) || nb < 0) grader_fail("bad input: blue count");
    std::vector<Blue> blue(nb);
    for (int i = 0; i < nb; i++) {
        long long x, y, g, c, d, v;
        if (!(fin >> x >> y >> g >> c >> d >> v)) grader_fail("bad input: blue base");
        if (x < 0 || x >= n || y < 0 || y >= m) grader_fail("bad input: blue base position");
        blue[i] = {g, c};
        blueAt[(size_t)x * m + y] = i;
    }
    int nr;
    if (!(fin >> nr) || nr < 0) grader_fail("bad input: red count");
    std::vector<Red> red(nr);
    long long W = 0;
    for (int i = 0; i < nr; i++) {
        long long x, y, g, c, d, v;
        if (!(fin >> x >> y >> g >> c >> d >> v)) grader_fail("bad input: red base");
        if (x < 0 || x >= n || y < 0 || y >= m) grader_fail("bad input: red base position");
        red[i] = {d, v, 0, d <= 0};
        redAt[(size_t)x * m + y] = i;
        W += v;
    }
    int k;
    if (!(fin >> k) || k < 0) grader_fail("bad input: fighter count");
    std::vector<Fighter> fs(k);
    for (int i = 0; i < k; i++) {
        long long x, y, G, C;
        if (!(fin >> x >> y >> G >> C)) grader_fail("bad input: fighter");
        if (x < 0 || x >= n || y < 0 || y >= m) grader_fail("bad input: fighter position");
        fs[i] = {(int)x, (int)y, G, C, 0, 0, false};
    }

    const int MAXF = 15000;
    const int DX[4] = {-1, 1, 0, 0}, DY[4] = {0, 0, -1, 1};
    long long V = 0;
    long long frames = 0, executed = 0, ignored = 0;

    // 256 MiB output cap (see DECISIONS.md): larger outputs are rejected.
    Reader r(argv[2], 256ULL << 20);
    if (!r.opened()) invalid("cannot open contestant output");

    const int MAXTOK = 5, MAXTOKLEN = 256;
    char tok[MAXTOK][MAXTOKLEN + 1];
    int tlen[MAXTOK];
    // exact keyword match on the stored token bytes (a NUL byte inside a token never matches)
    auto is_kw = [&](int i, const char* kw) { size_t n = strlen(kw); return (size_t)tlen[i] == n && memcmp(tok[i], kw, n) == 0; };
    bool done = false;
    while (!done) {
        // ---- tokenize one line (streaming, bounded)
        int ntok = 0;
        bool bad = false, any = false, eof = false;
        int c;
        while (true) {
            c = r.getc();
            if (c == -1) { eof = true; break; }
            any = true;
            if (c == '\n') break;
            if (is_ws(c)) continue;
            // start of a token
            int cur = ntok;
            if (ntok < MAXTOK) { tlen[cur] = 0; }
            ntok++;
            while (true) {
                if (cur < MAXTOK) {
                    if (tlen[cur] < MAXTOKLEN) tok[cur][tlen[cur]++] = (char)c;
                    else bad = true;
                }
                int p = r.peekc();
                if (p == -1 || is_ws(p)) break;
                c = r.getc();
            }
        }
        if (r.too_large()) invalid("output larger than 256 MiB");
        if (eof && !any) break;
        if (eof) done = true;
        if (ntok == 0) continue;
        if (ntok > MAXTOK) bad = true;
        for (int i = 0; i < std::min(ntok, MAXTOK); i++) tok[i][tlen[i]] = 0;

        if (ntok == 1 && !bad && is_kw(0, "OK")) {
            frames++;
            for (auto& f : fs) f.moved = false;
            if (frames == MAXF) {
                if (!r.only_ws_left()) {
                    if (r.too_large()) invalid("output larger than 256 MiB");
                    invalid("non-whitespace output after the 15000th OK");
                }
                break;
            }
            continue;
        }
        if (bad) { ignored++; continue; }
        long long a[MAXTOK];
        bool okn = true;
        for (int i = 1; i < ntok; i++)
            if (!parse_int(tok[i], tlen[i], a[i])) okn = false;
        if (!okn) { ignored++; continue; }
        bool did = false;
        if (is_kw(0, "move") && ntok == 3) {
            long long id = a[1], dir = a[2];
            if (id >= 0 && id < k && dir >= 0 && dir < 4) {
                Fighter& f = fs[id];
                int nx = f.x + DX[dir], ny = f.y + DY[dir];
                if (!f.moved && f.fuel >= 1 && nx >= 0 && nx < n && ny >= 0 && ny < m) {
                    int ri = redAt[(size_t)nx * m + ny];
                    if (ri < 0 || red[ri].dead) {
                        f.x = nx;
                        f.y = ny;
                        f.fuel--;
                        f.moved = true;
                        did = true;
                    }
                }
            }
        } else if (is_kw(0, "attack") && ntok == 4) {
            long long id = a[1], dir = a[2], cnt = a[3];
            if (id >= 0 && id < k && dir >= 0 && dir < 4) {
                Fighter& f = fs[id];
                int tx = f.x + DX[dir], ty = f.y + DY[dir];
                if (tx >= 0 && tx < n && ty >= 0 && ty < m && cnt >= 1 && cnt <= f.mis) {
                    int ri = redAt[(size_t)tx * m + ty];
                    if (ri >= 0 && !red[ri].dead) {
                        f.mis -= cnt;
                        red[ri].got += cnt;
                        if (red[ri].got >= red[ri].d) {
                            red[ri].dead = true;
                            V += red[ri].v;
                        }
                        did = true;
                    }
                }
            }
        } else if (is_kw(0, "fuel") && ntok == 3) {
            long long id = a[1], cnt = a[2];
            if (id >= 0 && id < k) {
                Fighter& f = fs[id];
                int bi = blueAt[(size_t)f.x * m + f.y];
                if (bi >= 0 && cnt >= 1 && cnt <= blue[bi].g && cnt <= f.G - f.fuel) {
                    blue[bi].g -= cnt;
                    f.fuel += cnt;
                    did = true;
                }
            }
        } else if (is_kw(0, "missile") && ntok == 3) {
            long long id = a[1], cnt = a[2];
            if (id >= 0 && id < k) {
                Fighter& f = fs[id];
                int bi = blueAt[(size_t)f.x * m + f.y];
                if (bi >= 0 && cnt >= 1 && cnt <= blue[bi].c && cnt <= f.C - f.mis) {
                    blue[bi].c -= cnt;
                    f.mis += cnt;
                    did = true;
                }
            }
        }
        if (did) executed++;
        else ignored++;
    }

    double pts;
    double plow = (W > 0) ? 100.0 * (double)V / (double)W : 0.0;
    if (plow <= 60.0) pts = std::max(0.0, plow);
    else pts = log_band((double)V / (0.6 * (double)W));
    char msg[300];
    snprintf(msg, sizeof msg, "OK: V=%lld W=%lld frames=%lld executed=%lld ignored=%lld", V, W, frames, executed, ignored);
    finish(pts, msg);
}
