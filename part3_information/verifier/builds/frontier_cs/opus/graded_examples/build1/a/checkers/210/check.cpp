// Checker for problem 210 (blue-side fighter scheduling simulation).
// Commands are executed in the order they appear; each "OK" line ends a frame.
// Malformed / unknown / infeasible command lines are ignored (no penalty).
#include "common.h"
#include <unordered_map>
using namespace chk;

struct Base { int x, y; long long g, c, d, v; long long hit = 0; bool dead = false; };
struct Fighter { int x, y; long long G, C, fuel = 0, mis = 0; long long movedFrame = -1; };

int main(int argc, char **argv) {
    if (argc < 3) finish(0, "usage: check <in> <out> [ref]");
    Reader in, out;
    if (!in.open(argv[1])) finish(0, "cannot open input");
    int n = (int)readInt(in, 1, 100000, "n"), m = (int)readInt(in, 1, 100000, "m");
    std::string row;
    for (int i = 0; i < n; i++) if (!in.token(row, 1000000)) finish(0, "bad input grid");
    std::vector<Base> blue, red;
    for (int side = 0; side < 2; side++) {
        long long N = readInt(in, 0, 10000000, "base count");
        auto &vec = side == 0 ? blue : red;
        for (long long i = 0; i < N; i++) {
            Base b;
            b.x = (int)readInt(in, 0, n - 1, "base x");
            b.y = (int)readInt(in, 0, m - 1, "base y");
            b.g = readInt(in, -1000000000LL, 1000000000LL, "g");
            b.c = readInt(in, -1000000000LL, 1000000000LL, "c");
            b.d = readInt(in, -1000000000LL, 1000000000LL, "d");
            b.v = readInt(in, -1000000000LL, 1000000000LL, "v");
            vec.push_back(b);
        }
    }
    int k = (int)readInt(in, 0, 1000000, "k");
    std::vector<Fighter> F(k);
    for (int i = 0; i < k; i++) {
        F[i].x = (int)readInt(in, 0, n - 1, "fighter x");
        F[i].y = (int)readInt(in, 0, m - 1, "fighter y");
        F[i].G = readInt(in, 0, 1000000000LL, "G");
        F[i].C = readInt(in, 0, 1000000000LL, "C");
    }
    // cell -> base index (blue: idx+1, red: -(idx+1))
    std::vector<int> cell((size_t)n * m, 0);
    for (size_t i = 0; i < blue.size(); i++) cell[(size_t)blue[i].x * m + blue[i].y] = (int)i + 1;
    for (size_t i = 0; i < red.size(); i++) cell[(size_t)red[i].x * m + red[i].y] = -(int)i - 1;
    long long W = 0;
    for (auto &r : red) W += r.v;

    if (!out.open(argv[2])) fail("cannot open contestant output");
    const long long MAXFRAMES = 15000;
    const int dx[4] = {-1, 1, 0, 0}, dy[4] = {0, 0, -1, 1};
    long long frame = 0, executed = 0, ignored = 0;
    std::string line;
    std::vector<std::string> tok;
    while (frame < MAXFRAMES) {
        bool tooLong = false;
        if (!out.readLine(line, 512, &tooLong)) break;
        if (tooLong) { ignored++; continue; }
        // split
        tok.clear();
        size_t p = 0;
        while (p < line.size() && tok.size() < 6) {
            while (p < line.size() && Reader::isSpace((unsigned char)line[p])) p++;
            if (p >= line.size()) break;
            size_t q = p;
            while (q < line.size() && !Reader::isSpace((unsigned char)line[q])) q++;
            tok.push_back(line.substr(p, q - p));
            p = q;
        }
        if (tok.empty()) continue;
        if (tok.size() == 1 && tok[0] == "OK") { frame++; continue; }
        const std::string &cmd = tok[0];
        long long a[4] = {0, 0, 0, 0};
        size_t need = cmd == "move" ? 3 : cmd == "attack" ? 4 : (cmd == "fuel" || cmd == "missile") ? 3 : 0;
        bool ok = need != 0 && tok.size() == need;
        for (size_t i = 1; ok && i < tok.size(); i++) ok = parseInt(tok[i], a[i - 1]);
        if (ok && (a[0] < 0 || a[0] >= k)) ok = false;
        if (!ok) { ignored++; continue; }
        Fighter &f = F[a[0]];
        bool done = false;
        if (cmd == "move") {
            long long d = a[1];
            if (d >= 0 && d < 4 && f.movedFrame != frame && f.fuel >= 1) {
                long long nx = f.x + dx[d], ny = f.y + dy[d];
                if (nx >= 0 && nx < n && ny >= 0 && ny < m) {
                    int c = cell[(size_t)nx * m + ny];
                    if (!(c < 0 && !red[-c - 1].dead)) {
                        f.x = (int)nx; f.y = (int)ny; f.fuel--; f.movedFrame = frame; done = true;
                    }
                }
            }
        } else if (cmd == "attack") {
            long long d = a[1], cnt = a[2];
            if (d >= 0 && d < 4 && cnt >= 1 && cnt <= f.mis) {
                long long nx = f.x + dx[d], ny = f.y + dy[d];
                if (nx >= 0 && nx < n && ny >= 0 && ny < m) {
                    int c = cell[(size_t)nx * m + ny];
                    if (c < 0 && !red[-c - 1].dead) {
                        Base &r = red[-c - 1];
                        f.mis -= cnt; r.hit += cnt;
                        if (r.hit >= r.d) r.dead = true;
                        done = true;
                    }
                }
            }
        } else {  // fuel / missile
            long long cnt = a[1];
            int c = cell[(size_t)f.x * m + f.y];
            if (cnt >= 0 && c > 0) {
                Base &b = blue[c - 1];
                if (cmd == "fuel") {
                    long long amt = std::min(cnt, std::min(std::max(0LL, b.g), f.G - f.fuel));
                    if (amt > 0) { b.g -= amt; f.fuel += amt; }
                } else {
                    long long amt = std::min(cnt, std::min(std::max(0LL, b.c), f.C - f.mis));
                    if (amt > 0) { b.c -= amt; f.mis += amt; }
                }
                done = true;
            }
        }
        if (done) executed++; else ignored++;
    }
    long long V = 0, destroyed = 0;
    for (auto &r : red) if (r.dead) { V += r.v; destroyed++; }

    double P;
    double Plow = W > 0 ? 100.0 * (double)V / (double)W : 0.0;
    if (Plow <= 60) P = std::max(0.0, Plow);
    else {
        double a0 = 0.6 * (double)W;
        P = (V > 0 && a0 > 0) ? std::min(100.0, 60 + std::log((double)V / a0)) : std::max(0.0, std::min(60.0, Plow));
    }
    finish(P, "OK V=" + std::to_string(V) + " W=" + std::to_string(W) + " destroyed=" + std::to_string(destroyed) +
                  " frames=" + std::to_string(frame) + " executed=" + std::to_string(executed) + " ignored=" + std::to_string(ignored));
}
