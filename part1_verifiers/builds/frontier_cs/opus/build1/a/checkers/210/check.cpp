// Checker for problem 210 (Military exercise, blue side): simulate frame commands, score
// the total value of destroyed red bases.
// usage: check <input> <output> <ref>
#include "ckcommon.h"
#include <algorithm>
using namespace ck;

struct Base { int x, y; long long g, c, d, v; long long recv = 0; bool destroyed = false; };
struct Fighter { int x, y; long long G, C, fuel = 0, mis = 0; };

static bool parseInt(const std::string& t, long long& v) { return parse_ll(t, v); }

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check in out [ref]");
    Reader In(argv[1]);
    std::string tok;
    long long n, m;
    if (!read_ll(In, n) || !read_ll(In, m) || n < 1 || m < 1 || n > 5000 || m > 5000) finish(0, "bad input");
    std::vector<std::string> grid(n);
    for (int i = 0; i < n; i++) {
        bool tl = false;
        if (!In.token(grid[i], (size_t)m + 1, &tl) || tl || (long long)grid[i].size() != m) finish(0, "bad input grid");
    }
    std::vector<Base> blue, red;
    for (int side = 0; side < 2; side++) {
        long long N; if (!read_ll(In, N) || N < 0) finish(0, "bad input");
        for (long long i = 0; i < N; i++) {
            Base b; long long x, y;
            if (!read_ll(In, x) || !read_ll(In, y) || !read_ll(In, b.g) || !read_ll(In, b.c) || !read_ll(In, b.d) || !read_ll(In, b.v)) finish(0, "bad input");
            if (x < 0 || y < 0 || x >= n || y >= m) finish(0, "bad input base position");
            b.x = (int)x; b.y = (int)y;
            (side == 0 ? blue : red).push_back(b);
        }
    }
    long long k; if (!read_ll(In, k) || k < 0) finish(0, "bad input");
    std::vector<Fighter> F(k);
    for (auto& f : F) {
        long long x, y;
        if (!read_ll(In, x) || !read_ll(In, y) || !read_ll(In, f.G) || !read_ll(In, f.C)) finish(0, "bad input");
        f.x = (int)x; f.y = (int)y;
    }
    // cell -> base index (blue / red)
    std::vector<int> blueAt(n * m, -1), redAt(n * m, -1);
    for (size_t i = 0; i < blue.size(); i++) blueAt[blue[i].x * m + blue[i].y] = (int)i;
    for (size_t i = 0; i < red.size(); i++) redAt[red[i].x * m + red[i].y] = (int)i;
    long long W = 0; for (auto& b : red) W += b.v;

    const int DX[4] = {-1, 1, 0, 0}, DY[4] = {0, 0, -1, 1};
    const long long MAXFRAMES = 15000;
    Reader R(argv[2]);
    std::string line;
    std::vector<char> moved(k, 0);
    long long frame = 0, V = 0, executed = 0, ignored = 0;
    std::vector<std::string> t; t.reserve(8);
    auto split = [&](const std::string& s) {
        t.clear(); size_t i = 0;
        while (i < s.size()) {
            while (i < s.size() && Reader::isws((unsigned char)s[i])) i++;
            if (i >= s.size()) break;
            size_t j = i; while (j < s.size() && !Reader::isws((unsigned char)s[j])) j++;
            if (t.size() >= 6) { t.push_back("x"); break; }
            t.push_back(s.substr(i, j - i)); i = j;
        }
    };
    bool tl = false;
    while (frame < MAXFRAMES && R.line(line, 200, &tl)) {
        if (tl) { ignored++; continue; }
        split(line);
        if (t.empty()) continue;
        if (t.size() == 1 && t[0] == "OK") {
            frame++;
            std::fill(moved.begin(), moved.end(), 0);
            continue;
        }
        long long id, a1, a2;
        bool ok = false;
        const std::string& cmd = t[0];
        if (cmd == "move" && t.size() == 3 && parseInt(t[1], id) && parseInt(t[2], a1)) {
            if (id >= 0 && id < k && a1 >= 0 && a1 < 4 && !moved[id] && F[id].fuel >= 1) {
                int nx = F[id].x + DX[a1], ny = F[id].y + DY[a1];
                if (nx >= 0 && ny >= 0 && nx < n && ny < m) {
                    int ri = redAt[nx * m + ny];
                    if (ri < 0 || red[ri].destroyed) {
                        F[id].x = nx; F[id].y = ny; F[id].fuel--; moved[id] = 1; ok = true;
                    }
                }
            }
        } else if (cmd == "attack" && t.size() == 4 && parseInt(t[1], id) && parseInt(t[2], a1) && parseInt(t[3], a2)) {
            if (id >= 0 && id < k && a1 >= 0 && a1 < 4 && a2 >= 1 && a2 <= F[id].mis) {
                int nx = F[id].x + DX[a1], ny = F[id].y + DY[a1];
                if (nx >= 0 && ny >= 0 && nx < n && ny < m) {
                    int ri = redAt[nx * m + ny];
                    if (ri >= 0 && !red[ri].destroyed) {
                        F[id].mis -= a2; red[ri].recv += a2; ok = true;
                        if (red[ri].recv >= red[ri].d) { red[ri].destroyed = true; V += red[ri].v; }
                    }
                }
            }
        } else if ((cmd == "fuel" || cmd == "missile") && t.size() == 3 && parseInt(t[1], id) && parseInt(t[2], a1)) {
            if (id >= 0 && id < k && a1 >= 1) {
                int bi = blueAt[F[id].x * m + F[id].y];
                if (bi >= 0) {
                    if (cmd == "fuel") {
                        long long amt = std::min({a1, blue[bi].g, F[id].G - F[id].fuel});
                        if (amt > 0) { blue[bi].g -= amt; F[id].fuel += amt; ok = true; }
                    } else {
                        long long amt = std::min({a1, blue[bi].c, F[id].C - F[id].mis});
                        if (amt > 0) { blue[bi].c -= amt; F[id].mis += amt; ok = true; }
                    }
                }
            }
        }
        if (ok) executed++; else ignored++;
    }
    long long destroyedCnt = 0; for (auto& b : red) destroyedCnt += b.destroyed;
    double P;
    double Plow = W > 0 ? 100.0 * (double)V / (double)W : 0.0;
    if (Plow <= 60) P = std::max(0.0, Plow);
    else {
        double a = 0.6 * (double)W;
        P = std::min(100.0, 60.0 + std::log((double)V / a));
    }
    printf("frames=%lld executed=%lld ignored=%lld destroyed=%lld/%zu V=%lld W=%lld\n",
           frame, executed, ignored, destroyedCnt, red.size(), V, W);
    finish(P);
}
