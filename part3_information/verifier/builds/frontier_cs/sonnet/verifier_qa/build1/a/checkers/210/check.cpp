// Problem 210: blue-side fighter scheduling simulation.
// usage: check <input> <contestant output> <reference (unused)>
// Rulings implemented (owner answers): commands act immediately in output order; a fighter makes at most one
// successful move per frame (failed moves do not consume it); fuel/missile/attack requests that exceed supply/capacity/
// carried amounts are ignored whole; red bases with d=0 are destroyed from the start (enterable, never counted in V,
// but counted in W); at most 15000 frames; non-whitespace after the 15000th OK => invalid (0); commands after the
// last OK belong to the final frame; malformed/unknown/infeasible lines are ignored.
#include "tok.h"

struct Fighter { int x, y; long long G, C, fuel = 0, miss = 0; bool moved = false; };
struct Blue { long long g, c; };
struct Red { long long d, v, recv = 0; bool destroyed = false; };

int main(int argc, char** argv) {
    install_guard(9.0);
    if (argc < 3) grader_failure("usage");
    FILE* fin = fopen(argv[1], "r");
    if (!fin) grader_failure("cannot open input");
    int n, m;
    if (fscanf(fin, "%d %d", &n, &m) != 2) grader_failure("bad input header");
    vector<string> map_(n);
    char buf[512];
    for (int i = 0; i < n; i++) {
        if (fscanf(fin, "%500s", buf) != 1) grader_failure("bad map row");
        map_[i] = buf;
    }
    vector<int> blueAt(n * m, -1), redAt(n * m, -1);
    int NB;
    if (fscanf(fin, "%d", &NB) != 1) grader_failure("bad blue count");
    vector<Blue> blue(NB);
    for (int i = 0; i < NB; i++) {
        int x, y;
        long long g, c, d, v;
        if (fscanf(fin, "%d %d %lld %lld %lld %lld", &x, &y, &g, &c, &d, &v) != 6) grader_failure("bad blue base");
        if (x < 0 || x >= n || y < 0 || y >= m) grader_failure("blue base out of map");
        blue[i] = {g, c};
        if (blueAt[x * m + y] < 0) blueAt[x * m + y] = i;
    }
    int NR;
    if (fscanf(fin, "%d", &NR) != 1) grader_failure("bad red count");
    vector<Red> red(NR);
    long long W = 0;
    for (int i = 0; i < NR; i++) {
        int x, y;
        long long g, c, d, v;
        if (fscanf(fin, "%d %d %lld %lld %lld %lld", &x, &y, &g, &c, &d, &v) != 6) grader_failure("bad red base");
        if (x < 0 || x >= n || y < 0 || y >= m) grader_failure("red base out of map");
        red[i].d = d;
        red[i].v = v;
        if (d <= 0) red[i].destroyed = true;  // defense 0: destroyed from the start
        W += v;
        if (redAt[x * m + y] < 0) redAt[x * m + y] = i;
    }
    int k;
    if (fscanf(fin, "%d", &k) != 1) grader_failure("bad fighter count");
    vector<Fighter> fs(k);
    for (int i = 0; i < k; i++) {
        long long G, C;
        int x, y;
        if (fscanf(fin, "%d %d %lld %lld", &x, &y, &G, &C) != 4) grader_failure("bad fighter");
        fs[i].x = x; fs[i].y = y; fs[i].G = G; fs[i].C = C;
    }
    fclose(fin);

    Reader rd(argv[2]);
    if (!rd.opened()) fail("cannot open output");
    long long V = 0;
    const int dx[4] = {-1, 1, 0, 0}, dy[4] = {0, 0, -1, 1};
    int frames = 0;
    bool done = false, truncated = false;
    string line;
    long long lineCount = 0;
    auto parseNum = [&](const string& s, long long& v) { return parse_ll(s, v); };
    while (!done) {
        // ---- read one line ----
        line.clear();
        bool tooLong = false;
        int c;
        bool gotAny = false;
        while ((c = rd.get()) != -1 && c != '\n') {
            gotAny = true;
            if (line.size() < 200) line.push_back((char)c);
            else tooLong = true;
        }
        if (c == -1 && !gotAny) break;  // EOF
        if ((++lineCount & 4095) == 0) {
            if (clock() > 6.0 * CLOCKS_PER_SEC) { truncated = true; break; }
        }
        if (tooLong) continue;  // malformed, ignored
        // tokenise
        vector<string> tk;
        {
            size_t i = 0;
            while (i < line.size()) {
                while (i < line.size() && is_ws((unsigned char)line[i])) i++;
                size_t j = i;
                while (j < line.size() && !is_ws((unsigned char)line[j])) j++;
                if (j > i) tk.push_back(line.substr(i, j - i));
                i = j;
            }
        }
        if (tk.empty()) continue;
        if (tk.size() == 1 && tk[0] == "OK") {
            frames++;
            for (auto& f : fs) f.moved = false;
            if (frames >= 15000) {
                if (!rd.only_ws_left()) fail("non-whitespace output after the 15000th OK");
                done = true;
            }
            continue;
        }
        long long id, a1, a2;
        const string& cmd = tk[0];
        if (cmd == "move" && tk.size() == 3) {
            if (!parseNum(tk[1], id) || !parseNum(tk[2], a1)) continue;
            if (id < 0 || id >= k || a1 < 0 || a1 > 3) continue;
            Fighter& f = fs[id];
            if (f.moved || f.fuel < 1) continue;
            int nx = f.x + dx[a1], ny = f.y + dy[a1];
            if (nx < 0 || nx >= n || ny < 0 || ny >= m) continue;
            int r = redAt[nx * m + ny];
            if (r >= 0 && !red[r].destroyed) continue;
            f.x = nx; f.y = ny; f.fuel--; f.moved = true;
        } else if (cmd == "fuel" && tk.size() == 3) {
            if (!parseNum(tk[1], id) || !parseNum(tk[2], a1)) continue;
            if (id < 0 || id >= k || a1 <= 0) continue;
            Fighter& f = fs[id];
            int b = blueAt[f.x * m + f.y];
            if (b < 0) continue;
            if (a1 > blue[b].g || a1 > f.G - f.fuel) continue;
            blue[b].g -= a1;
            f.fuel += a1;
        } else if (cmd == "missile" && tk.size() == 3) {
            if (!parseNum(tk[1], id) || !parseNum(tk[2], a1)) continue;
            if (id < 0 || id >= k || a1 <= 0) continue;
            Fighter& f = fs[id];
            int b = blueAt[f.x * m + f.y];
            if (b < 0) continue;
            if (a1 > blue[b].c || a1 > f.C - f.miss) continue;
            blue[b].c -= a1;
            f.miss += a1;
        } else if (cmd == "attack" && tk.size() == 4) {
            if (!parseNum(tk[1], id) || !parseNum(tk[2], a1) || !parseNum(tk[3], a2)) continue;
            if (id < 0 || id >= k || a1 < 0 || a1 > 3 || a2 <= 0) continue;
            Fighter& f = fs[id];
            if (a2 > f.miss) continue;
            int tx = f.x + dx[a1], ty = f.y + dy[a1];
            if (tx < 0 || tx >= n || ty < 0 || ty >= m) continue;
            int r = redAt[tx * m + ty];
            if (r < 0 || red[r].destroyed) continue;
            f.miss -= a2;
            red[r].recv += a2;
            if (red[r].recv >= red[r].d) { red[r].destroyed = true; V += red[r].v; }
        }
        // anything else: ignored
    }
    double Plow = W > 0 ? 100.0 * (double)V / (double)W : 0.0, P;
    if (Plow <= 60.0) P = max(0.0, Plow);
    else {
        double a = 0.6 * (double)W;
        P = min(100.0, 60.0 + log((double)V / a));
    }
    char out[200];
    snprintf(out, sizeof out, "ok: V=%lld W=%lld frames=%d%s", V, W, frames, truncated ? " (output truncated by time guard)" : "");
    finish(P, out);
}
