// Checker for problem 210 (blue-side fighter scheduling): simulates the command stream and scores
// the total value V of destroyed red bases relative to W = total value of all red bases.
#include "common.h"
#include <algorithm>
using namespace chk;

struct Base { int x, y; long long g, c, d, v; long long recv = 0; bool destroyed = false; };
struct Fighter { int x, y; long long G, C, fuel = 0, mis = 0; int movedFrame = -1; };

static bool splitTokens(const std::string& s, std::vector<std::string>& t) {
    t.clear();
    size_t i = 0;
    while (i < s.size()) {
        while (i < s.size() && (s[i] == ' ' || s[i] == '\t' || s[i] == '\r' || s[i] == '\f' || s[i] == '\v')) ++i;
        if (i >= s.size()) break;
        size_t j = i;
        while (j < s.size() && !(s[j] == ' ' || s[j] == '\t' || s[j] == '\r' || s[j] == '\f' || s[j] == '\v')) ++j;
        t.push_back(s.substr(i, j - i));
        if (t.size() > 5) return false;
        i = j;
    }
    return true;
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <input> <output> [ref]");
    // ---------------- input (trusted)
    Reader in(argv[1]);
    long long n, m;
    if (!in.readInt(n, 1, 100000) || !in.readInt(m, 1, 100000)) finish(0, "bad input file");
    std::vector<std::string> grid(n);
    for (long long i = 0; i < n; ++i) {
        bool tl;
        if (!in.token(grid[i], (size_t)m + 1, &tl) || (long long)grid[i].size() != m) finish(0, "bad input grid");
    }
    auto readBases = [&](std::vector<Base>& v) {
        long long cnt;
        if (!in.readInt(cnt, 0, 100000000)) finish(0, "bad input bases");
        v.resize(cnt);
        for (auto& b : v) {
            long long x, y;
            if (!in.readInt(x, 0, n - 1) || !in.readInt(y, 0, m - 1)) finish(0, "bad input base position");
            b.x = (int)x; b.y = (int)y;
            if (!in.readLL(b.g) || !in.readLL(b.c) || !in.readLL(b.d) || !in.readLL(b.v)) finish(0, "bad input base data");
        }
    };
    std::vector<Base> blue, red;
    readBases(blue);
    readBases(red);
    long long k;
    if (!in.readInt(k, 0, 1000000)) finish(0, "bad input fighters");
    std::vector<Fighter> fs(k);
    for (auto& f : fs) {
        long long x, y;
        if (!in.readInt(x, 0, n - 1) || !in.readInt(y, 0, m - 1) || !in.readLL(f.G) || !in.readLL(f.C)) finish(0, "bad input fighter");
        f.x = (int)x; f.y = (int)y;
    }
    std::vector<int> blueAt(n * m, -1), redAt(n * m, -1);
    for (size_t i = 0; i < blue.size(); ++i) { int c = blue[i].x * (int)m + blue[i].y; if (blueAt[c] < 0) blueAt[c] = (int)i; }
    for (size_t i = 0; i < red.size(); ++i) { int c = red[i].x * (int)m + red[i].y; if (redAt[c] < 0) redAt[c] = (int)i; }
    long long W = 0;
    for (auto& r : red) W += r.v;

    const int dx[4] = {-1, 1, 0, 0}, dy[4] = {0, 0, -1, 1};
    // a cell is blocked if it is a red base (by grid or by base list) that is not yet destroyed
    auto blocked = [&](int x, int y) {
        int c = x * (int)m + y;
        if (redAt[c] >= 0) return !red[redAt[c]].destroyed;
        return grid[x][y] == '#';   // '#' without a base record can never be destroyed
    };

    // ---------------- simulate the contestant's command stream
    const int MAXF = 15000;
    Reader out(argv[2]);
    std::string line;
    std::vector<std::string> t;
    int frame = 0;               // index of the current frame (0-based)
    long long V = 0, executed = 0, ignored = 0;
    bool tooLong = false;
    while (frame < MAXF && out.line(line, 256, &tooLong)) {
        if (tooLong) { ++ignored; continue; }
        if (!splitTokens(line, t)) { ++ignored; continue; }
        if (t.empty()) continue;
        if (t.size() == 1 && t[0] == "OK") { ++frame; continue; }
        long long a[3];
        bool ok = true;
        const std::string& cmd = t[0];
        size_t need = (cmd == "attack") ? 4 : (cmd == "move" || cmd == "fuel" || cmd == "missile") ? 3 : 0;
        if (need == 0 || t.size() != need) { ++ignored; continue; }
        for (size_t i = 1; i < need; ++i) if (!Reader::parseLL(t[i], a[i - 1])) ok = false;
        if (!ok || a[0] < 0 || a[0] >= k) { ++ignored; continue; }
        Fighter& f = fs[a[0]];
        if (cmd == "move") {
            long long dir = a[1];
            if (dir < 0 || dir > 3 || f.movedFrame == frame || f.fuel < 1) { ++ignored; continue; }
            int nx = f.x + dx[dir], ny = f.y + dy[dir];
            if (nx < 0 || nx >= n || ny < 0 || ny >= m || blocked(nx, ny)) { ++ignored; continue; }
            f.x = nx; f.y = ny; f.fuel -= 1; f.movedFrame = frame; ++executed;
        } else if (cmd == "attack") {
            long long dir = a[1], cnt = a[2];
            if (dir < 0 || dir > 3 || cnt < 1 || cnt > f.mis) { ++ignored; continue; }
            int nx = f.x + dx[dir], ny = f.y + dy[dir];
            if (nx < 0 || nx >= n || ny < 0 || ny >= m) { ++ignored; continue; }
            int r = redAt[nx * (int)m + ny];
            if (r < 0 || red[r].destroyed) { ++ignored; continue; }
            f.mis -= cnt;
            red[r].recv += cnt;
            if (red[r].recv >= red[r].d) { red[r].destroyed = true; V += red[r].v; }
            ++executed;
        } else {  // fuel / missile
            long long cnt = a[1];
            int b = blueAt[f.x * (int)m + f.y];
            if (cnt < 1 || b < 0) { ++ignored; continue; }
            Base& B = blue[b];
            if (cmd == "fuel") {
                long long tr = std::min({cnt, std::max(0LL, B.g), std::max(0LL, f.G - f.fuel)});
                if (tr <= 0) { ++ignored; continue; }
                B.g -= tr; f.fuel += tr;
            } else {
                long long tr = std::min({cnt, std::max(0LL, B.c), std::max(0LL, f.C - f.mis)});
                if (tr <= 0) { ++ignored; continue; }
                B.c -= tr; f.mis += tr;
            }
            ++executed;
        }
    }

    double pts = 0;
    if (W > 0) {
        double Plow = 100.0 * (double)V / (double)W;
        pts = bandScore(Plow, (double)V / (0.6 * (double)W));
    }
    finish(pts, "OK V=" + std::to_string(V) + " W=" + std::to_string(W) + " frames=" + std::to_string(frame) +
                    " executed=" + std::to_string(executed) + " ignored=" + std::to_string(ignored));
}
