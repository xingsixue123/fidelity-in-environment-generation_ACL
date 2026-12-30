// Checker / simulator for problem 210 (Military Exercise, blue side).
// usage: check <input> <contestant output> <reference (unused)>
//
// Semantics (see DECISIONS.md):
//  * Frames are delimited by lines equal to "OK" (surrounding whitespace ignored).
//    At most 15000 frames are simulated; anything after the 15000th OK is ignored.
//    Commands after the last OK (unterminated final frame) are still executed if
//    fewer than 15000 frames have been completed.
//  * Commands of a frame are executed sequentially in output order against the
//    current state.  Malformed / unknown / infeasible lines are ignored.
//  * move: at most one successful move per fighter per frame; needs fuel >= 1;
//    target inside the grid and not an undestroyed red base.
//  * attack: count >= 0 and <= carried missiles; adjacent target must be an
//    undestroyed red base.  received += count; destroyed when received >= d.
//    Destruction only happens through an attack (a d=0 base needs an attack).
//  * fuel / missile: fighter must stand on a blue base; count >= 0; transferred
//    amount = min(count, base supply, capacity - carried)  ("up to").
#include "common.h"
#include <algorithm>

struct Base { int x, y; long long g, c, d, v; long long recv = 0; bool destroyed = false; };
struct Fighter { int x, y; long long G, C, fuel = 0, mis = 0; int movedFrame = -1; };

static bool parseLL(const char* s, long long& v) {
    // strict integer: optional sign, 1..18 digits, nothing else
    int i = 0;
    bool neg = false;
    if (s[i] == '-' || s[i] == '+') { neg = s[i] == '-'; i++; }
    if (s[i] < '0' || s[i] > '9') return false;
    long long r = 0;
    int dg = 0;
    while (s[i] >= '0' && s[i] <= '9') {
        if (++dg > 18) return false;
        r = r * 10 + (s[i] - '0');
        i++;
    }
    if (s[i] != 0) return false;
    v = neg ? -r : r;
    return true;
}

int main(int argc, char** argv) {
    if (argc < 3) reject("usage");
    Reader in(argv[1]);
    int n, m;
    if (!in.readInt(n, 1, 100000) || !in.readInt(m, 1, 100000)) reject("bad input");
    std::vector<std::string> grid(n);
    for (int i = 0; i < n; i++)
        if (!in.token(grid[i], 1000000) || (int)grid[i].size() != m) reject("bad input grid");
    std::vector<int> blueAt((size_t)n * m, -1), redAt((size_t)n * m, -1);
    std::vector<Base> blue, red;
    for (int side = 0; side < 2; side++) {
        int cnt;
        if (!in.readInt(cnt, 0, 100000000)) reject("bad input");
        auto& vec = side == 0 ? blue : red;
        vec.resize(cnt);
        for (int i = 0; i < cnt; i++) {
            Base& b = vec[i];
            if (!in.readInt(b.x, 0, n - 1) || !in.readInt(b.y, 0, m - 1) || !in.readLL(b.g) || !in.readLL(b.c) ||
                !in.readLL(b.d) || !in.readLL(b.v))
                reject("bad input base");
            (side == 0 ? blueAt : redAt)[(size_t)b.x * m + b.y] = i;
        }
    }
    int k;
    if (!in.readInt(k, 0, 1000000)) reject("bad input");
    std::vector<Fighter> F(k);
    for (int i = 0; i < k; i++) {
        long long G, C;
        if (!in.readInt(F[i].x, 0, n - 1) || !in.readInt(F[i].y, 0, m - 1) || !in.readLL(G) || !in.readLL(C))
            reject("bad input fighter");
        F[i].G = G;
        F[i].C = C;
    }
    long long W = 0;
    for (auto& b : red) W += b.v;

    const int dx[4] = {-1, 1, 0, 0}, dy[4] = {0, 0, -1, 1};
    const int MAXF = 15000;
    long long V = 0;
    int frame = 0;  // number of completed frames
    long long executed = 0, ignored = 0;

    Reader out(argv[2]);
    std::string line;
    bool tooLong;
    while (frame < MAXF && out.readLine(line, 256, tooLong)) {
        if (tooLong) { ignored++; continue; }
        // tokenize (max 5 tokens matter; more tokens => malformed)
        char buf[260];
        size_t L = line.size();
        memcpy(buf, line.data(), L);
        buf[L] = 0;
        char* tok[6];
        int nt = 0;
        bool extra = false;
        for (char* p = buf; *p;) {
            while (*p && Reader::isWS((unsigned char)*p)) *p++ = 0;
            if (!*p) break;
            if (nt == 6) { extra = true; break; }
            tok[nt++] = p;
            while (*p && !Reader::isWS((unsigned char)*p)) p++;
        }
        if (nt == 0) continue;  // blank line
        if (nt == 1 && !extra && strcmp(tok[0], "OK") == 0) { frame++; continue; }
        if (extra) { ignored++; continue; }
        long long a1, a2, a3;
        bool ok = false;
        if (strcmp(tok[0], "move") == 0 && nt == 3 && parseLL(tok[1], a1) && parseLL(tok[2], a2)) {
            if (a1 >= 0 && a1 < k && a2 >= 0 && a2 < 4) {
                Fighter& f = F[a1];
                int nx = f.x + dx[a2], ny = f.y + dy[a2];
                if (f.movedFrame != frame && f.fuel >= 1 && nx >= 0 && nx < n && ny >= 0 && ny < m) {
                    int r = redAt[(size_t)nx * m + ny];
                    if (r < 0 || red[r].destroyed) {
                        f.x = nx; f.y = ny; f.fuel--; f.movedFrame = frame;
                        ok = true;
                    }
                }
            }
        } else if (strcmp(tok[0], "attack") == 0 && nt == 4 && parseLL(tok[1], a1) && parseLL(tok[2], a2) &&
                   parseLL(tok[3], a3)) {
            if (a1 >= 0 && a1 < k && a2 >= 0 && a2 < 4 && a3 >= 0) {
                Fighter& f = F[a1];
                int nx = f.x + dx[a2], ny = f.y + dy[a2];
                if (a3 <= f.mis && nx >= 0 && nx < n && ny >= 0 && ny < m) {
                    int r = redAt[(size_t)nx * m + ny];
                    if (r >= 0 && !red[r].destroyed) {
                        f.mis -= a3;
                        red[r].recv += a3;
                        if (red[r].recv >= red[r].d) { red[r].destroyed = true; V += red[r].v; }
                        ok = true;
                    }
                }
            }
        } else if ((strcmp(tok[0], "fuel") == 0 || strcmp(tok[0], "missile") == 0) && nt == 3 &&
                   parseLL(tok[1], a1) && parseLL(tok[2], a2)) {
            if (a1 >= 0 && a1 < k && a2 >= 0) {
                Fighter& f = F[a1];
                int b = blueAt[(size_t)f.x * m + f.y];
                if (b >= 0) {
                    Base& B = blue[b];
                    if (tok[0][0] == 'f') {
                        long long amt = std::min(a2, std::min(B.g, f.G - f.fuel));
                        if (amt > 0) { B.g -= amt; f.fuel += amt; }
                    } else {
                        long long amt = std::min(a2, std::min(B.c, f.C - f.mis));
                        if (amt > 0) { B.c -= amt; f.mis += amt; }
                    }
                    ok = true;
                }
            }
        }
        if (ok) executed++; else ignored++;
    }

    double Plow = W > 0 ? 100.0 * (double)V / (double)W : 0.0;
    double pts;
    if (Plow <= 60.0) pts = std::max(0.0, Plow);
    else {
        double a = 0.6 * (double)W;
        pts = std::min(100.0, 60.0 + std::log((double)V / a));
    }
    char msg[200];
    snprintf(msg, sizeof msg, "V=%lld W=%lld frames=%d executed=%lld ignored=%lld", V, W, frame, executed, ignored);
    finish(pts, msg);
}
