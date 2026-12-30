// Checker for problem 210 (blue-side fighter scheduling simulation).
#include <bits/stdc++.h>
#include "common.h"
using namespace std;

static const int MAX_FRAMES = 15000;
static const long long MAX_LINES = 10000000;   // safety cap on processed output lines

struct Base { int x, y; long long g, c, d, v; long long recv = 0; bool destroyed = false; };
struct Fighter { int x, y; long long G, C, fuel = 0, mis = 0; int movedFrame = -1; };

static bool parse_cmd_int(const string& s, long long& v) { return parse_ll(s, v); }

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <in> <out> [ref]");
    Reader in, out;
    if (!in.open(argv[1])) finish(0, "cannot open input");
    if (!out.open(argv[2])) reject("cannot open output");
    string t;
    auto rd = [&](const char* what) -> long long {
        long long v;
        if (!in.token(t, 4096) || !parse_ll(t, v)) finish(0, (string("bad input: ") + what).c_str());
        return v;
    };
    int n = (int)rd("n"), m = (int)rd("m");
    if (n < 1 || m < 1 || n > 5000 || m > 5000) finish(0, "bad input size");
    vector<string> grid(n);
    for (int i = 0; i < n; i++) { in.token(grid[i], 10000); if ((int)grid[i].size() != m) finish(0, "bad input row"); }
    vector<Base> blue, red;
    for (int side = 0; side < 2; side++) {
        long long cntb = rd("base count");
        if (cntb < 0 || cntb > 10000000) finish(0, "bad input base count");
        auto& vec = side == 0 ? blue : red;
        for (long long i = 0; i < cntb; i++) {
            Base b;
            b.x = (int)rd("x"); b.y = (int)rd("y");
            b.g = rd("g"); b.c = rd("c"); b.d = rd("d"); b.v = rd("v");
            if (b.x < 0 || b.x >= n || b.y < 0 || b.y >= m) finish(0, "bad input base position");
            vec.push_back(b);
        }
    }
    long long k = rd("k");
    if (k < 0 || k > 1000) finish(0, "bad input k");
    vector<Fighter> F(k);
    for (auto& f : F) {
        f.x = (int)rd("fx"); f.y = (int)rd("fy"); f.G = rd("G"); f.C = rd("C");
        if (f.x < 0 || f.x >= n || f.y < 0 || f.y >= m) finish(0, "bad input fighter position");
    }
    vector<int> redAt((size_t)n * m, -1), blueAt((size_t)n * m, -1);
    for (int i = 0; i < (int)red.size(); i++) redAt[(size_t)red[i].x * m + red[i].y] = i;
    for (int i = 0; i < (int)blue.size(); i++) blueAt[(size_t)blue[i].x * m + blue[i].y] = i;
    long long W = 0;
    for (auto& b : red) W += b.v;

    const int dx[4] = {-1, 1, 0, 0}, dy[4] = {0, 0, -1, 1};
    long long V = 0;
    int frame = 0;  // index of the frame currently being executed (0-based)
    long long lines = 0, executed = 0, ignored = 0;
    string line;
    vector<string> tok;
    while (frame < MAX_FRAMES && lines < MAX_LINES) {
        bool toolong = false;
        if (!out.getline(line, 256, &toolong)) break;
        lines++;
        // tokenize
        tok.clear();
        {
            size_t i = 0;
            while (i < line.size()) {
                while (i < line.size() && Reader::isws((unsigned char)line[i])) i++;
                size_t j = i;
                while (j < line.size() && !Reader::isws((unsigned char)line[j])) j++;
                if (j > i) tok.push_back(line.substr(i, j - i));
                i = j;
            }
        }
        if (tok.empty()) continue;
        if (toolong) { ignored++; continue; }
        if (tok.size() == 1 && tok[0] == "OK") { frame++; continue; }
        const string& cmd = tok[0];
        long long a[3];
        bool ok = true;
        size_t need = (cmd == "attack") ? 4 : 3;
        if (cmd != "move" && cmd != "attack" && cmd != "fuel" && cmd != "missile") ok = false;
        if (ok && tok.size() != need) ok = false;
        for (size_t i = 1; ok && i < need; i++) if (!parse_cmd_int(tok[i], a[i - 1])) ok = false;
        if (ok && (a[0] < 0 || a[0] >= k)) ok = false;
        if (!ok) { ignored++; continue; }
        Fighter& f = F[a[0]];
        bool done = false;
        if (cmd == "move") {
            long long dir = a[1];
            if (dir >= 0 && dir <= 3 && f.movedFrame != frame && f.fuel >= 1) {
                int nx = f.x + dx[dir], ny = f.y + dy[dir];
                if (nx >= 0 && nx < n && ny >= 0 && ny < m) {
                    int r = redAt[(size_t)nx * m + ny];
                    if (r < 0 || red[r].destroyed) {
                        f.x = nx; f.y = ny; f.fuel--; f.movedFrame = frame; done = true;
                    }
                }
            }
        } else if (cmd == "attack") {
            long long dir = a[1], cnt = a[2];
            if (dir >= 0 && dir <= 3 && cnt >= 0 && cnt <= f.mis) {
                int nx = f.x + dx[dir], ny = f.y + dy[dir];
                if (nx >= 0 && nx < n && ny >= 0 && ny < m) {
                    int r = redAt[(size_t)nx * m + ny];
                    if (r >= 0 && !red[r].destroyed) {
                        f.mis -= cnt;
                        red[r].recv += cnt;
                        if (red[r].recv >= red[r].d) { red[r].destroyed = true; V += red[r].v; }
                        done = true;
                    }
                }
            }
        } else {  // fuel / missile
            long long cnt = a[1];
            int b = blueAt[(size_t)f.x * m + f.y];
            if (b >= 0 && cnt >= 0) {
                if (cmd == "fuel") {
                    long long amt = min(cnt, min(blue[b].g, f.G - f.fuel));
                    if (amt < 0) amt = 0;
                    blue[b].g -= amt; f.fuel += amt;
                } else {
                    long long amt = min(cnt, min(blue[b].c, f.C - f.mis));
                    if (amt < 0) amt = 0;
                    blue[b].c -= amt; f.mis += amt;
                }
                done = true;
            }
        }
        if (done) executed++; else ignored++;
    }
    double P_low = W > 0 ? 100.0 * (double)V / (double)W : 0.0;
    double P;
    if (P_low <= 60) P = max(0.0, P_low);
    else P = min(100.0, 60.0 + log((double)V / (0.6 * (double)W)));
    char buf[256];
    snprintf(buf, sizeof buf, "OK V=%lld W=%lld frames=%d executed=%lld ignored=%lld", V, W, frame, executed, ignored);
    finish(P, buf);
}
