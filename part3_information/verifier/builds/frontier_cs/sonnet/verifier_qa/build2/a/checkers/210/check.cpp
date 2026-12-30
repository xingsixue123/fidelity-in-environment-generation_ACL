// Checker for problem 210 (Military Exercise, blue side).
// usage: check <input> <contestant output> <reference (unused)>
// The output is streamed and simulated line by line. Malformed / unknown / infeasible command lines
// are ignored; "OK" closes a frame; at most 15000 frames, any non-whitespace content after the
// 15000th OK makes the output invalid. If the CPU budget runs out while reading, the part that has
// been simulated so far is scored (equivalent to the output ending early).
#include <bits/stdc++.h>
using namespace std;

static void finish(double pts, const string& msg) {
    printf("%s\n", msg.c_str());
    if (pts < 0) pts = 0;
    if (pts > 100) pts = 100;
    printf("POINTS %.6f\n", pts);
    exit(0);
}

int n, m;
vector<string> grid;
struct Blue { long long fuel, miss; };
struct Red { long long d, v, got; bool destroyed; };
vector<Blue> blues;
vector<Red> reds;
vector<int> blueAt, redAt;   // per cell, -1 if none
struct Fighter { int x, y; long long fuel, miss, G, C; bool moved; };
vector<Fighter> fs;
long long Vsum = 0, Wsum = 0;

static const int DX[4] = {-1, 1, 0, 0}, DY[4] = {0, 0, -1, 1};

static bool parseLL(const string& s, long long& out) {
    size_t i = 0;
    bool neg = false;
    if (i < s.size() && s[i] == '-') { neg = true; i++; }
    if (i >= s.size() || s.size() - i > 18) return false;
    long long v = 0;
    for (; i < s.size(); i++) {
        if (s[i] < '0' || s[i] > '9') return false;
        v = v * 10 + (s[i] - '0');
    }
    out = neg ? -v : v;
    return true;
}

static void execCommand(const vector<string>& tk) {
    int k = fs.size();
    const string& c = tk[0];
    if (c == "move" && tk.size() == 3) {
        long long id, d;
        if (!parseLL(tk[1], id) || !parseLL(tk[2], d)) return;
        if (id < 0 || id >= k || d < 0 || d > 3) return;
        Fighter& f = fs[id];
        if (f.moved || f.fuel < 1) return;
        int nx = f.x + DX[d], ny = f.y + DY[d];
        if (nx < 0 || nx >= n || ny < 0 || ny >= m) return;
        int r = redAt[nx * m + ny];
        if (r >= 0 && !reds[r].destroyed) return;
        f.x = nx; f.y = ny; f.fuel--; f.moved = true;
    } else if (c == "attack" && tk.size() == 4) {
        long long id, d, cnt;
        if (!parseLL(tk[1], id) || !parseLL(tk[2], d) || !parseLL(tk[3], cnt)) return;
        if (id < 0 || id >= k || d < 0 || d > 3 || cnt <= 0) return;
        Fighter& f = fs[id];
        if (cnt > f.miss) return;
        int nx = f.x + DX[d], ny = f.y + DY[d];
        if (nx < 0 || nx >= n || ny < 0 || ny >= m) return;
        int r = redAt[nx * m + ny];
        if (r < 0 || reds[r].destroyed) return;
        f.miss -= cnt;
        reds[r].got += cnt;
        if (reds[r].got >= reds[r].d) { reds[r].destroyed = true; Vsum += reds[r].v; }
    } else if ((c == "fuel" || c == "missile") && tk.size() == 3) {
        long long id, cnt;
        if (!parseLL(tk[1], id) || !parseLL(tk[2], cnt)) return;
        if (id < 0 || id >= k || cnt <= 0) return;
        Fighter& f = fs[id];
        int b = blueAt[f.x * m + f.y];
        if (b < 0) return;
        if (c == "fuel") {
            if (cnt > blues[b].fuel || cnt > f.G - f.fuel) return;
            blues[b].fuel -= cnt; f.fuel += cnt;
        } else {
            if (cnt > blues[b].miss || cnt > f.C - f.miss) return;
            blues[b].miss -= cnt; f.miss += cnt;
        }
    }
}

int main(int argc, char** argv) {
    if (argc < 3) { printf("usage\nPOINTS 0\n"); return 0; }
    {
        ifstream in(argv[1]);
        if (!(in >> n >> m)) { printf("bad input\nPOINTS 0\n"); return 0; }
        grid.resize(n);
        for (auto& r : grid) in >> r;
        blueAt.assign(n * m, -1); redAt.assign(n * m, -1);
        int nb; in >> nb;
        for (int i = 0; i < nb; i++) {
            int x, y; long long g, c, d, v;
            in >> x >> y >> g >> c >> d >> v;
            blues.push_back({g, c});
            if (blueAt[x * m + y] < 0) blueAt[x * m + y] = i;
        }
        int nr; in >> nr;
        for (int i = 0; i < nr; i++) {
            int x, y; long long g, c, d, v;
            in >> x >> y >> g >> c >> d >> v;
            reds.push_back({d, v, 0, d <= 0});
            Wsum += v;
            if (redAt[x * m + y] < 0) redAt[x * m + y] = i;
        }
        int k; in >> k;
        for (int i = 0; i < k; i++) {
            Fighter f; in >> f.x >> f.y >> f.G >> f.C;
            f.fuel = 0; f.miss = 0; f.moved = false;
            fs.push_back(f);
        }
    }
    FILE* fo = fopen(argv[2], "rb");
    if (!fo) finish(0, "cannot open output");
    long long framesDone = 0, linesRead = 0;
    bool truncated = false;
    string line;
    bool lineTooLong = false;
    static char buf[1 << 20];
    auto isws = [](char ch) { return ch == ' ' || ch == '\t' || ch == '\r' || ch == '\v' || ch == '\f'; };
    auto processLine = [&](string& ln) {
        // trim
        size_t b = 0, e = ln.size();
        while (b < e && isws(ln[b])) b++;
        while (e > b && isws(ln[e - 1])) e--;
        if (b == e) return;
        if (framesDone >= 15000) finish(0, "non-whitespace content after the 15000th OK");
        if (lineTooLong) return;   // malformed, ignored
        string t = ln.substr(b, e - b);
        if (t == "OK") {
            framesDone++;
            for (auto& f : fs) f.moved = false;
            return;
        }
        vector<string> tk;
        size_t p = 0;
        while (p < t.size()) {
            while (p < t.size() && isws(t[p])) p++;
            size_t q = p;
            while (q < t.size() && !isws(t[q])) q++;
            if (q > p) tk.push_back(t.substr(p, q - p));
            p = q;
            if (tk.size() > 6) break;
        }
        if (tk.empty()) return;
        execCommand(tk);
    };
    size_t r;
    bool stop = false;
    while (!stop && (r = fread(buf, 1, sizeof buf, fo)) > 0) {
        for (size_t i = 0; i < r; i++) {
            char ch = buf[i];
            if (ch == '\n') {
                processLine(line);
                line.clear(); lineTooLong = false;
                if ((++linesRead & 0xFFFF) == 0 && (double)clock() / CLOCKS_PER_SEC > 7.0) { truncated = true; stop = true; break; }
            } else {
                if (line.size() < 4096) line.push_back(ch);
                else lineTooLong = true;
            }
        }
    }
    if (!stop) processLine(line);   // unterminated last line
    fclose(fo);
    double P;
    if (Wsum <= 0) P = 0;
    else {
        double Plow = 100.0 * (double)Vsum / (double)Wsum;
        if (Plow <= 60.0) P = max(0.0, Plow);
        else {
            double a = 0.6 * (double)Wsum;
            P = min(100.0, 60.0 + log((double)Vsum / a));
        }
    }
    char msg[200];
    snprintf(msg, sizeof msg, "V=%lld W=%lld frames=%lld%s", Vsum, Wsum, framesDone, truncated ? " (output truncated by CPU budget)" : "");
    finish(P, msg);
}
