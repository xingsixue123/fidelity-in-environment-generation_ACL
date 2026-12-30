// Problem 210 (Military Exercise, blue side): simulate the per-frame commands and score the destroyed red value.
#include "ckcommon.h"
using namespace std;

struct Base { int x, y; long long g, c, d, v; long long recv = 0; bool destroyed = false; };
struct Fighter { int x, y; long long G, C; long long fuel = 0, mis = 0; };

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    Reader in;
    if (!in.open(argv[1])) finish(0, "cannot open input");
    long long n, m;
    if (!in.readInt(n) || !in.readInt(m) || n < 1 || m < 1 || n > 2000 || m > 2000) finish(0, "bad input");
    vector<string> grid(n);
    for (auto& s : grid) { if (!in.token(s, 4000) || (long long)s.size() != m) finish(0, "bad input"); }
    auto readBases = [&](vector<Base>& v) {
        long long k;
        if (!in.readInt(k) || k < 0) finish(0, "bad input");
        v.resize(k);
        for (auto& b : v) {
            long long x, y, g, c, d, val;
            if (!in.readInt(x) || !in.readInt(y) || !in.readInt(g) || !in.readInt(c) || !in.readInt(d) || !in.readInt(val)) finish(0, "bad input");
            b.x = (int)x; b.y = (int)y; b.g = g; b.c = c; b.d = d; b.v = val;
        }
    };
    vector<Base> blue, red;
    readBases(blue);
    readBases(red);
    long long K;
    if (!in.readInt(K) || K < 0) finish(0, "bad input");
    vector<Fighter> F(K);
    for (auto& f : F) {
        long long x, y, G, C;
        if (!in.readInt(x) || !in.readInt(y) || !in.readInt(G) || !in.readInt(C)) finish(0, "bad input");
        f.x = (int)x; f.y = (int)y; f.G = G; f.C = C;
    }
    double W = 0;
    for (auto& b : red) W += (double)b.v;
    // cell -> base index
    vector<int> blueAt(n * m, -1), redAt(n * m, -1);
    auto inGrid = [&](int x, int y) { return x >= 0 && x < n && y >= 0 && y < m; };
    for (size_t i = 0; i < blue.size(); i++) if (inGrid(blue[i].x, blue[i].y)) blueAt[(long long)blue[i].x * m + blue[i].y] = (int)i;
    for (size_t i = 0; i < red.size(); i++) if (inGrid(red[i].x, red[i].y)) redAt[(long long)red[i].x * m + red[i].y] = (int)i;
    for (auto& f : F) if (!inGrid(f.x, f.y)) finish(0, "bad input (fighter outside the map)");

    const int DX[4] = {-1, 1, 0, 0}, DY[4] = {0, 0, -1, 1};
    double V = 0;
    const int MAXF = 15000;

    Reader out;
    if (!out.open(argv[2], 128ULL << 20)) finish(0, "cannot open output");
    vector<char> moved(K, 0);
    int frame = 0;
    string ln;
    bool pending = false;  // commands read since the last OK
    auto endFrame = [&]() { frame++; fill(moved.begin(), moved.end(), 0); pending = false; };
    while (frame < MAXF && out.line(ln, 256)) {
        // trim
        size_t a = 0, b = ln.size();
        while (a < b && isspace((unsigned char)ln[a])) a++;
        while (b > a && isspace((unsigned char)ln[b - 1])) b--;
        string s = ln.substr(a, b - a);
        if (s.empty()) continue;
        if (s == "OK") { endFrame(); continue; }
        // parse command
        vector<string> tok;
        {
            size_t i = 0;
            while (i < s.size()) {
                while (i < s.size() && isspace((unsigned char)s[i])) i++;
                size_t j = i;
                while (j < s.size() && !isspace((unsigned char)s[j])) j++;
                if (j > i) tok.push_back(s.substr(i, j - i));
                i = j;
                if (tok.size() > 5) break;
            }
        }
        pending = true;
        auto toInt = [&](const string& t, long long& v) {
            if (t.empty() || t.size() > 12) return false;
            size_t i = 0; bool neg = false;
            if (t[0] == '-') { neg = true; i = 1; }
            if (i >= t.size()) return false;
            long long x = 0;
            for (; i < t.size(); i++) { if (t[i] < '0' || t[i] > '9') return false; x = x * 10 + (t[i] - '0'); }
            v = neg ? -x : x;
            return true;
        };
        const string& cmd = tok[0];
        long long id, dir, cnt;
        if (cmd == "move" && tok.size() == 3 && toInt(tok[1], id) && toInt(tok[2], dir)) {
            if (id < 0 || id >= K || dir < 0 || dir > 3 || moved[id]) continue;
            Fighter& f = F[id];
            if (f.fuel < 1) continue;
            long long nx = f.x + DX[dir], ny = f.y + DY[dir];
            if (nx < 0 || nx >= n || ny < 0 || ny >= m) continue;
            int ri = redAt[nx * m + ny];
            if (ri >= 0 && !red[ri].destroyed) continue;
            f.x = (int)nx; f.y = (int)ny; f.fuel--; moved[id] = 1;
        } else if (cmd == "attack" && tok.size() == 4 && toInt(tok[1], id) && toInt(tok[2], dir) && toInt(tok[3], cnt)) {
            if (id < 0 || id >= K || dir < 0 || dir > 3 || cnt < 0) continue;
            Fighter& f = F[id];
            if (cnt > f.mis) continue;
            long long nx = f.x + DX[dir], ny = f.y + DY[dir];
            if (nx < 0 || nx >= n || ny < 0 || ny >= m) continue;
            int ri = redAt[nx * m + ny];
            if (ri < 0 || red[ri].destroyed) continue;
            f.mis -= cnt;
            red[ri].recv += cnt;
            if (red[ri].recv >= red[ri].d) { red[ri].destroyed = true; V += (double)red[ri].v; }
        } else if ((cmd == "fuel" || cmd == "missile") && tok.size() == 3 && toInt(tok[1], id) && toInt(tok[2], cnt)) {
            if (id < 0 || id >= K || cnt <= 0) continue;
            Fighter& f = F[id];
            int bi = blueAt[(long long)f.x * m + f.y];
            if (bi < 0) continue;
            Base& bb = blue[bi];
            if (cmd == "fuel") {
                long long t = min(cnt, min(bb.g, f.G - f.fuel));
                if (t > 0) { f.fuel += t; bb.g -= t; }
            } else {
                long long t = min(cnt, min(bb.c, f.C - f.mis));
                if (t > 0) { f.mis += t; bb.c -= t; }
            }
        }
        // anything else: malformed / unknown -> ignored
    }
    // commands after the last OK (unterminated frame) are applied as read above; nothing more to do
    (void)pending;
    double P;
    if (W <= 0) P = 0;
    else {
        double Plow = 100.0 * V / W;
        if (Plow <= 60.0) P = max(0.0, Plow);
        else {
            double a = 0.6 * W;
            P = min(100.0, 60.0 + log(V / a));
        }
    }
    char buf[160]; snprintf(buf, sizeof buf, "ok: frames=%d V=%.0f W=%.0f", frame, V, W);
    finish(P, buf);
}
