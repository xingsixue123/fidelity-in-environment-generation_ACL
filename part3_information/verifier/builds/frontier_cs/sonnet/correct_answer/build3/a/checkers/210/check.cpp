// Checker for 210 "Military Exercise" (blue side): simulate the per-frame commands and score the destroyed value.
#include "ck.h"

struct Base { int x, y; long long fuel, missiles, def, val; bool destroyed = false; };
struct Fighter { int x, y; long long G, C, fuel = 0, miss = 0; int movedFrame = -1; };

static bool toInt(const string& s, long long& v) {
    if (s.empty() || s.size() > 12) return false;
    size_t i = 0; bool neg = false;
    if (s[0] == '-') { neg = true; i = 1; if (s.size() == 1) return false; }
    long long x = 0;
    for (; i < s.size(); i++) { if (s[i] < '0' || s[i] > '9') return false; x = x * 10 + (s[i] - '0'); }
    v = neg ? -x : x; return true;
}

int main(int argc, char** argv) {
    if (argc < 3) fail("usage");
    string in;
    if (!readFile(argv[1], in, 1 << 27)) fail("cannot read input");
    Tok ti(in);
    long long n, m;
    if (!ti.nextInt(n) || !ti.nextInt(m) || n < 1 || m < 1) fail("bad input");
    vector<string> grid(n);
    for (auto& r : grid) { if (!ti.nextWord(r) || (long long)r.size() != m) fail("bad input"); }
    vector<Base> blue, red;
    auto readBases = [&](vector<Base>& v) {
        long long cnt; if (!ti.nextInt(cnt) || cnt < 0) fail("bad input");
        for (long long i = 0; i < cnt; i++) {
            long long x, y, g, c, d, val;
            if (!ti.nextInt(x) || !ti.nextInt(y) || !ti.nextInt(g) || !ti.nextInt(c) || !ti.nextInt(d) || !ti.nextInt(val)) fail("bad input");
            if (x < 0 || x >= n || y < 0 || y >= m) fail("bad input");
            Base b; b.x = (int)x; b.y = (int)y; b.fuel = g; b.missiles = c; b.def = d; b.val = val;
            v.push_back(b);
        }
    };
    readBases(blue); readBases(red);
    long long K; if (!ti.nextInt(K) || K < 0) fail("bad input");
    vector<Fighter> fs(K);
    for (auto& f : fs) {
        long long x, y, G, C;
        if (!ti.nextInt(x) || !ti.nextInt(y) || !ti.nextInt(G) || !ti.nextInt(C)) fail("bad input");
        f.x = (int)x; f.y = (int)y; f.G = G; f.C = C;
    }
    vector<int> blueAt(n * m, -1), redAt(n * m, -1);
    for (size_t i = 0; i < blue.size(); i++) blueAt[blue[i].x * m + blue[i].y] = (int)i;
    for (size_t i = 0; i < red.size(); i++) redAt[red[i].x * m + red[i].y] = (int)i;
    long long W = 0; for (auto& b : red) W += b.val;
    vector<char> permBlock(n * m, 0);   // '#' cells not backed by a listed red base stay blocked forever
    for (int i = 0; i < n; i++) for (int j = 0; j < m; j++) if (grid[i][j] == '#' && redAt[i * m + j] < 0) permBlock[i * m + j] = 1;

    string out;
    if (!readFile(argv[2], out, 96u << 20)) fail("output unreadable or too large");
    static const int dx[4] = {-1, 1, 0, 0}, dy[4] = {0, 0, -1, 1};
    int frame = 0;
    long long V = 0;
    size_t pos = 0;
    bool anyLine = false;
    while (pos < out.size() && frame < 15000) {
        size_t e = out.find('\n', pos);
        if (e == string::npos) e = out.size();
        string line = out.substr(pos, e - pos);
        pos = e + 1;
        // tokenise
        vector<string> tk; { size_t i = 0; while (i < line.size()) { while (i < line.size() && (unsigned char)line[i] <= ' ') i++; size_t j = i; while (j < line.size() && (unsigned char)line[j] > ' ') j++; if (j > i) tk.push_back(line.substr(i, j - i)); i = j; } }
        if (tk.empty()) continue;
        anyLine = true;
        if (tk.size() == 1 && tk[0] == "OK") { frame++; continue; }
        long long id, a, b;
        if (tk[0] == "move" && tk.size() == 3 && toInt(tk[1], id) && toInt(tk[2], a)) {
            if (id < 0 || id >= K || a < 0 || a > 3) continue;
            Fighter& f = fs[id];
            if (f.movedFrame == frame) continue;           // one move per frame
            if (f.fuel < 1) continue;
            int nx = f.x + dx[a], ny = f.y + dy[a];
            if (nx < 0 || nx >= n || ny < 0 || ny >= m) continue;
            int cell = nx * m + ny;
            if (permBlock[cell]) continue;
            int rb = redAt[cell];
            if (rb >= 0 && !red[rb].destroyed) continue;
            if (rb < 0 && grid[nx][ny] == '#') continue;
            f.x = nx; f.y = ny; f.fuel--; f.movedFrame = frame;
        } else if (tk[0] == "attack" && tk.size() == 4 && toInt(tk[1], id) && toInt(tk[2], a) && toInt(tk[3], b)) {
            if (id < 0 || id >= K || a < 0 || a > 3 || b < 0) continue;
            Fighter& f = fs[id];
            int nx = f.x + dx[a], ny = f.y + dy[a];
            if (nx < 0 || nx >= n || ny < 0 || ny >= m) continue;
            int rb = redAt[nx * m + ny];
            if (rb < 0 || red[rb].destroyed) continue;
            if (b > f.miss) continue;
            f.miss -= b; red[rb].def -= b;
            if (red[rb].def <= 0) { red[rb].destroyed = true; V += red[rb].val; }
        } else if ((tk[0] == "fuel" || tk[0] == "missile") && tk.size() == 3 && toInt(tk[1], id) && toInt(tk[2], a)) {
            if (id < 0 || id >= K || a <= 0) continue;
            Fighter& f = fs[id];
            int bb = blueAt[f.x * m + f.y];
            if (bb < 0) continue;
            if (tk[0] == "fuel") { long long t = min({a, blue[bb].fuel, f.G - f.fuel}); if (t > 0) { f.fuel += t; blue[bb].fuel -= t; } }
            else { long long t = min({a, blue[bb].missiles, f.C - f.miss}); if (t > 0) { f.miss += t; blue[bb].missiles -= t; } }
        }
        // anything else: ignored
    }
    (void)anyLine;
    double P;
    if (W <= 0) P = 0;
    else {
        double Pl = 100.0 * (double)V / (double)W;
        if (Pl <= 60.0) P = Pl;
        else P = min(100.0, 60.0 + log((double)V / (0.6 * (double)W)));
    }
    char msg[160]; snprintf(msg, sizeof msg, "ok V=%lld W=%lld frames=%d", V, W, frame);
    emit(P, msg);
}
