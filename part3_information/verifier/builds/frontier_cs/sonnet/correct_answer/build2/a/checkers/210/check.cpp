// Checker for problem 210 (military exercise, blue side): frame-by-frame simulation.
// usage: check <input> <output> <reference(unused)>
#include "reader.h"
using namespace std;

struct BlueBase { long long fuel, missiles; };
struct RedBase { long long def, val, got; bool destroyed; };
struct Fighter { int x, y; long long G, C, fuel, missiles; };

static bool parseTok(const string& s, long long& v) { return Reader::parseInt(s, v); }

int main(int argc, char** argv) {
    if (argc < 3) { emit_points(0); return 0; }
    try {
        Reader in(argv[1]);
        long long n, m;
        if (!in.readInt(n) || !in.readInt(m) || n < 1 || m < 1 || n > 5000 || m > 5000) { puts("bad input"); emit_points(0); return 0; }
        vector<string> grid(n);
        for (auto& r : grid) if (!in.token(r, 10000) || (long long)r.size() != m) { puts("bad input"); emit_points(0); return 0; }
        auto rd = [&](long long& v) { return in.readInt(v); };
        // base index per cell: >=0 blue index ; red stored separately
        vector<int> blueAt(n * m, -1), redAt(n * m, -1);
        vector<BlueBase> blue; vector<RedBase> red;
        long long nb;
        if (!rd(nb) || nb < 0) { puts("bad input"); emit_points(0); return 0; }
        for (long long i = 0; i < nb; i++) {
            long long x, y, g, c, d, v;
            if (!rd(x) || !rd(y) || !rd(g) || !rd(c) || !rd(d) || !rd(v) || x < 0 || y < 0 || x >= n || y >= m) { puts("bad input"); emit_points(0); return 0; }
            blueAt[x * m + y] = (int)blue.size();
            blue.push_back({g, c});
        }
        long long nr;
        if (!rd(nr) || nr < 0) { puts("bad input"); emit_points(0); return 0; }
        double W = 0;
        for (long long i = 0; i < nr; i++) {
            long long x, y, g, c, d, v;
            if (!rd(x) || !rd(y) || !rd(g) || !rd(c) || !rd(d) || !rd(v) || x < 0 || y < 0 || x >= n || y >= m) { puts("bad input"); emit_points(0); return 0; }
            redAt[x * m + y] = (int)red.size();
            red.push_back({d, v, 0, false});
            W += (double)v;
        }
        long long k;
        if (!rd(k) || k < 0 || k > 1000) { puts("bad input"); emit_points(0); return 0; }
        vector<Fighter> fs(k);
        for (long long i = 0; i < k; i++) {
            long long x, y, G, C;
            if (!rd(x) || !rd(y) || !rd(G) || !rd(C) || x < 0 || y < 0 || x >= n || y >= m) { puts("bad input"); emit_points(0); return 0; }
            fs[i] = {(int)x, (int)y, G, C, 0, 0};
        }

        const int dx[4] = {-1, 1, 0, 0}, dy[4] = {0, 0, -1, 1};
        const int MAXF = 15000;
        Reader out(argv[2], (size_t)64 << 20);
        if (!out.opened()) { puts("cannot open output"); emit_points(0); return 0; }
        vector<int> movedIn(k, -1);
        int frame = 0;               // index of the current frame
        bool any = false;            // commands seen in the current unterminated frame
        long long executed = 0, ignored = 0;
        string line;
        vector<string> tok;
        while (frame < MAXF && out.getline(line, 1 << 16)) {
            // tokenise
            tok.clear();
            {
                size_t i = 0;
                while (i < line.size()) {
                    while (i < line.size() && Reader::isws((unsigned char)line[i])) i++;
                    size_t j = i;
                    while (j < line.size() && !Reader::isws((unsigned char)line[j])) j++;
                    if (j > i) { tok.push_back(line.substr(i, j - i)); if (tok.size() > 6) break; }
                    i = j;
                }
            }
            if (tok.empty()) continue;
            if (tok.size() == 1 && tok[0] == "OK") { frame++; any = false; continue; }
            any = true;
            const string& cmd = tok[0];
            long long id = -1, a = 0, b = 0;
            bool ok = false;
            if (cmd == "move" && tok.size() == 3) ok = parseTok(tok[1], id) && parseTok(tok[2], a);
            else if (cmd == "attack" && tok.size() == 4) ok = parseTok(tok[1], id) && parseTok(tok[2], a) && parseTok(tok[3], b);
            else if ((cmd == "fuel" || cmd == "missile") && tok.size() == 3) ok = parseTok(tok[1], id) && parseTok(tok[2], a);
            if (!ok || id < 0 || id >= k) { ignored++; continue; }
            Fighter& f = fs[id];
            if (cmd == "move") {
                if (a < 0 || a > 3 || movedIn[id] == frame || f.fuel < 1) { ignored++; continue; }
                int nx = f.x + dx[a], ny = f.y + dy[a];
                if (nx < 0 || ny < 0 || nx >= n || ny >= m) { ignored++; continue; }
                int ri = redAt[nx * m + ny];
                if (ri >= 0 && !red[ri].destroyed) { ignored++; continue; }
                f.x = nx; f.y = ny; f.fuel--; movedIn[id] = frame; executed++;
            } else if (cmd == "attack") {
                if (a < 0 || a > 3 || b < 0 || b > f.missiles) { ignored++; continue; }
                int nx = f.x + dx[a], ny = f.y + dy[a];
                if (nx < 0 || ny < 0 || nx >= n || ny >= m) { ignored++; continue; }
                int ri = redAt[nx * m + ny];
                if (ri < 0 || red[ri].destroyed) { ignored++; continue; }
                f.missiles -= b; red[ri].got += b;
                if (red[ri].got >= red[ri].def) red[ri].destroyed = true;
                executed++;
            } else { // fuel / missile
                int bi = blueAt[f.x * m + f.y];
                if (bi < 0 || a <= 0) { ignored++; continue; }
                if (cmd == "fuel") {
                    long long t = min({a, blue[bi].fuel, f.G - f.fuel});
                    if (t < 0) t = 0;
                    f.fuel += t; blue[bi].fuel -= t;
                } else {
                    long long t = min({a, blue[bi].missiles, f.C - f.missiles});
                    if (t < 0) t = 0;
                    f.missiles += t; blue[bi].missiles -= t;
                }
                executed++;
            }
        }
        double V = 0;
        for (auto& r : red) if (r.destroyed) V += (double)r.val;
        printf("frames=%d executed=%lld ignored=%lld V=%.0f W=%.0f\n", frame + (any ? 1 : 0), executed, ignored, V, W);
        double P = 0;
        if (W > 0) {
            double Plow = 100.0 * V / W;
            if (Plow <= 60) P = max(0.0, Plow);
            else P = min(100.0, 60 + log(V / (0.6 * W)));
        }
        emit_points(P);
    } catch (...) {
        emit_points(0);
    }
    return 0;
}
