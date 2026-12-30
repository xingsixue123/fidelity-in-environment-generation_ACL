// Checker / simulator for problem 210 (fighter scheduling, blue side).
// Malformed, unknown or infeasible command lines are ignored (statement rule); only the reward matters.
#include "ckio.h"
#include <vector>
#include <string>
#include <algorithm>

struct Fighter { int x, y; long long G, C, fuel, mis; bool moved; };
struct Blue { long long fuel, mis; };
struct Red { long long d, recv, v; bool dead; };

static const int DX[4] = {-1, 1, 0, 0};
static const int DY[4] = {0, 0, -1, 1};

static int split(const std::string& s, std::string tok[], int maxt) {
    int n = 0;
    size_t i = 0;
    while (i < s.size()) {
        while (i < s.size() && is_ws((unsigned char)s[i])) i++;
        if (i >= s.size()) break;
        size_t j = i;
        while (j < s.size() && !is_ws((unsigned char)s[j])) j++;
        if (n >= maxt) return maxt + 1;
        tok[n++].assign(s, i, j - i);
        i = j;
    }
    return n;
}

int main(int argc, char** argv) {
    if (argc < 3) fail("usage: check in out [ref]");
    Reader in(argv[1]);
    long long n, m;
    if (!in.read_int(n, 1, 100000) || !in.read_int(m, 1, 100000)) fail("bad input file");
    std::vector<std::string> g(n);
    for (long long i = 0; i < n; i++) {
        if (in.token(g[i], (size_t)m + 5) != 0 || (long long)g[i].size() != m) fail("bad input file (grid)");
    }
    std::vector<int> blueAt(n * m, -1), redAt(n * m, -1);
    long long nb, nr, k;
    if (!in.read_int(nb, 0, 10000000)) fail("bad input file");
    std::vector<Blue> blue(nb);
    for (long long i = 0; i < nb; i++) {
        long long x, y, gg, c, d, v;
        if (!in.read_int(x, 0, n - 1) || !in.read_int(y, 0, m - 1) || !in.read_int(gg, 0, 1LL << 40) ||
            !in.read_int(c, 0, 1LL << 40) || !in.read_int(d, -(1LL << 40), 1LL << 40) || !in.read_int(v, -(1LL << 40), 1LL << 40))
            fail("bad input file (blue base)");
        blue[i] = {gg, c};
        blueAt[x * m + y] = (int)i;
    }
    if (!in.read_int(nr, 0, 10000000)) fail("bad input file");
    std::vector<Red> red(nr);
    long long W = 0;
    for (long long i = 0; i < nr; i++) {
        long long x, y, gg, c, d, v;
        if (!in.read_int(x, 0, n - 1) || !in.read_int(y, 0, m - 1) || !in.read_int(gg, -(1LL << 40), 1LL << 40) ||
            !in.read_int(c, -(1LL << 40), 1LL << 40) || !in.read_int(d, 0, 1LL << 40) || !in.read_int(v, 0, 1LL << 40))
            fail("bad input file (red base)");
        red[i] = {d, 0, v, false};
        redAt[x * m + y] = (int)i;
        W += v;
    }
    if (!in.read_int(k, 0, 1000000)) fail("bad input file");
    std::vector<Fighter> F(k);
    for (long long i = 0; i < k; i++) {
        long long x, y, G, C;
        if (!in.read_int(x, 0, n - 1) || !in.read_int(y, 0, m - 1) || !in.read_int(G, 0, 1LL << 40) || !in.read_int(C, 0, 1LL << 40))
            fail("bad input file (fighter)");
        F[i] = {(int)x, (int)y, G, C, 0, 0, false};
    }
    // A cell is blocked for movement if it is a red base ('#') that is not destroyed.
    auto blocked = [&](int x, int y) -> bool {
        int r = redAt[x * m + y];
        if (r >= 0) return !red[r].dead;
        return g[x][y] == '#';  // '#' without a listed base: never destroyable
    };

    Reader out(argv[2]);
    if (!out.ok()) fail("cannot open output");
    const long long MAXF = 15000;
    long long frame = 0, V = 0, executed = 0, ignored = 0;
    std::string line, tok[6];
    bool trunc = false;
    while (frame < MAXF && out.line(line, 256, &trunc)) {
        if (trunc) { ignored++; continue; }
        int nt = split(line, tok, 5);
        if (nt == 0) continue;  // blank line: no effect
        if (nt == 1 && tok[0] == "OK") {
            frame++;
            for (auto& f : F) f.moved = false;
            continue;
        }
        long long id, a1, a2;
        bool ok = false;
        if (tok[0] == "move" && nt == 3 && parse_ll(tok[1], id) && parse_ll(tok[2], a1) && id >= 0 && id < k && a1 >= 0 && a1 < 4) {
            Fighter& f = F[id];
            int nx = f.x + DX[a1], ny = f.y + DY[a1];
            if (!f.moved && f.fuel >= 1 && nx >= 0 && nx < n && ny >= 0 && ny < m && !blocked(nx, ny)) {
                f.x = nx; f.y = ny; f.fuel--; f.moved = true;
                ok = true;
            }
        } else if (tok[0] == "attack" && nt == 4 && parse_ll(tok[1], id) && parse_ll(tok[2], a1) && parse_ll(tok[3], a2) &&
                   id >= 0 && id < k && a1 >= 0 && a1 < 4 && a2 >= 0) {
            Fighter& f = F[id];
            int nx = f.x + DX[a1], ny = f.y + DY[a1];
            if (a2 <= f.mis && nx >= 0 && nx < n && ny >= 0 && ny < m) {
                int r = redAt[nx * m + ny];
                if (r >= 0 && !red[r].dead) {
                    f.mis -= a2;
                    red[r].recv += a2;
                    if (red[r].recv >= red[r].d) { red[r].dead = true; V += red[r].v; }
                    ok = true;
                }
            }
        } else if ((tok[0] == "fuel" || tok[0] == "missile") && nt == 3 && parse_ll(tok[1], id) && parse_ll(tok[2], a1) &&
                   id >= 0 && id < k && a1 >= 0) {
            Fighter& f = F[id];
            int b = blueAt[f.x * m + f.y];
            if (b >= 0) {
                // transfer up to the remaining base supply and the free capacity (clamped)
                if (tok[0] == "fuel") {
                    long long t = std::min({a1, blue[b].fuel, f.G - f.fuel});
                    if (t < 0) t = 0;
                    blue[b].fuel -= t; f.fuel += t;
                } else {
                    long long t = std::min({a1, blue[b].mis, f.C - f.mis});
                    if (t < 0) t = 0;
                    blue[b].mis -= t; f.mis += t;
                }
                ok = true;
            }
        }
        if (ok) executed++; else ignored++;
    }
    long long destroyed = 0;
    for (auto& r : red) destroyed += r.dead;
    note("frames=%lld executed=%lld ignored=%lld destroyed=%lld/%lld V=%lld W=%lld", frame, executed, ignored, destroyed, nr, V, W);
    if (W <= 0) finish(0.0);
    double low = 100.0 * (double)V / (double)W;
    double pts = (V > 0) ? log_band(low, (double)V / (0.6 * (double)W)) : 0.0;
    finish(pts);
}
