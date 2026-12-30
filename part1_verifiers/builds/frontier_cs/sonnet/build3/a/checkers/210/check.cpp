// Checker for problem 210 (Military Exercise, blue side).  usage: check <input> <contestant output> <reference(ignored)>
// Simulates the per-frame commands; malformed / infeasible command lines are ignored (as the statement says).
#include <bits/stdc++.h>
using namespace std;
typedef long long ll;
static void finish(double p, const string& msg) {
    if (!(p >= 0)) p = 0;
    if (p > 100) p = 100;
    string m = msg; for (char& ch : m) if ((unsigned char)ch < 32 || (unsigned char)ch > 126) ch = '?';
    if (m.size() > 600) m.resize(600);
    printf("%s\nPOINTS %.6f\n", m.c_str(), p);
    exit(0);
}
static const int MAXFRAMES = 15000;
static const ll MAXBYTES = 40LL << 20;   // we never look beyond this many bytes of output
static const size_t MAXLINE = 4096;       // longer lines are treated as malformed

struct Base { int x, y; ll g, c, d, v; };
struct Fighter { int x, y; ll G, C, fuel = 0, miss = 0; bool moved = false; };

static bool parseInt(const char*& p, ll& v) {   // parses a (possibly signed) integer token, advances p past it
    while (*p == ' ' || *p == '\t') p++;
    const char* q = p; bool neg = false;
    if (*q == '-' || *q == '+') { neg = (*q == '-'); q++; }
    if (*q < '0' || *q > '9') return false;
    ll x = 0; int nd = 0;
    while (*q >= '0' && *q <= '9') { if (nd < 18) x = x * 10 + (*q - '0'); nd++; q++; }
    if (nd > 18) return false;
    if (*q != 0 && *q != ' ' && *q != '\t') return false;
    v = neg ? -x : x; p = q; return true;
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    FILE* fi = fopen(argv[1], "r"); if (!fi) finish(0, "cannot open input");
    int n, m; if (fscanf(fi, "%d %d", &n, &m) != 2) finish(0, "bad input");
    vector<string> grid(n); { static char buf[1024]; for (int i = 0; i < n; i++) { if (fscanf(fi, "%1000s", buf) != 1) finish(0, "bad input"); grid[i] = buf; } }
    auto readBases = [&](vector<Base>& v) {
        int k; if (fscanf(fi, "%d", &k) != 1) finish(0, "bad input");
        v.resize(k);
        for (auto& b : v) if (fscanf(fi, "%d %d %lld %lld %lld %lld", &b.x, &b.y, &b.g, &b.c, &b.d, &b.v) != 6) finish(0, "bad input");
    };
    vector<Base> blue, red; readBases(blue); readBases(red);
    int K; if (fscanf(fi, "%d", &K) != 1) finish(0, "bad input");
    vector<Fighter> F(K);
    for (auto& f : F) if (fscanf(fi, "%d %d %lld %lld", &f.x, &f.y, &f.G, &f.C) != 4) finish(0, "bad input");
    vector<vector<int>> blueAt(n, vector<int>(m, -1)), redAt(n, vector<int>(m, -1));
    for (int i = 0; i < (int)blue.size(); i++) blueAt[blue[i].x][blue[i].y] = i;
    for (int i = 0; i < (int)red.size(); i++) redAt[red[i].x][red[i].y] = i;
    vector<char> destroyed(red.size(), 0); vector<ll> recv(red.size(), 0);
    vector<ll> gRem(blue.size()), cRem(blue.size());
    for (size_t i = 0; i < blue.size(); i++) { gRem[i] = blue[i].g; cRem[i] = blue[i].c; }
    ll W = 0; for (auto& b : red) W += b.v;
    ll V = 0;
    const int dx[4] = {-1, 1, 0, 0}, dy[4] = {0, 0, -1, 1};

    FILE* fo = fopen(argv[2], "rb"); if (!fo) finish(0, "cannot open output");
    int frames = 0; ll bytes = 0; ll okCmds = 0, ignored = 0;
    string line; bool eof = false; int c;
    auto process = [&](const string& raw) {
        // returns true if the line is the frame terminator
        size_t a = 0, b = raw.size();
        while (a < b && isspace((unsigned char)raw[a])) a++;
        while (b > a && isspace((unsigned char)raw[b - 1])) b--;
        if (a == b) return false;
        string s = raw.substr(a, b - a);
        if (s == "OK") return true;
        if (s.size() > MAXLINE) { ignored++; return false; }
        size_t sp = s.find_first_of(" \t"); string cmd = s.substr(0, sp);
        const char* p = s.c_str() + (sp == string::npos ? s.size() : sp);
        ll a1 = 0, a2 = 0, a3 = 0;
        if (cmd == "move") {
            if (!parseInt(p, a1) || !parseInt(p, a2)) { ignored++; return false; }
            while (*p == ' ' || *p == '\t') { p++; }
            if (*p) { ignored++; return false; }
            if (a1 < 0 || a1 >= K || a2 < 0 || a2 > 3) { ignored++; return false; }
            Fighter& f = F[a1];
            int nx = f.x + dx[a2], ny = f.y + dy[a2];
            if (f.moved || f.fuel < 1 || nx < 0 || nx >= n || ny < 0 || ny >= m) { ignored++; return false; }
            int r = redAt[nx][ny]; if (r >= 0 && !destroyed[r]) { ignored++; return false; }
            f.x = nx; f.y = ny; f.fuel--; f.moved = true; okCmds++;
        } else if (cmd == "attack") {
            if (!parseInt(p, a1) || !parseInt(p, a2) || !parseInt(p, a3)) { ignored++; return false; }
            while (*p == ' ' || *p == '\t') { p++; }
            if (*p) { ignored++; return false; }
            if (a1 < 0 || a1 >= K || a2 < 0 || a2 > 3 || a3 < 0) { ignored++; return false; }
            Fighter& f = F[a1];
            int nx = f.x + dx[a2], ny = f.y + dy[a2];
            if (nx < 0 || nx >= n || ny < 0 || ny >= m || a3 > f.miss) { ignored++; return false; }
            int r = redAt[nx][ny]; if (r < 0 || destroyed[r]) { ignored++; return false; }
            f.miss -= a3; recv[r] += a3; okCmds++;
            if (recv[r] >= red[r].d) { destroyed[r] = 1; V += red[r].v; }
        } else if (cmd == "fuel" || cmd == "missile") {
            if (!parseInt(p, a1) || !parseInt(p, a2)) { ignored++; return false; }
            while (*p == ' ' || *p == '\t') { p++; }
            if (*p) { ignored++; return false; }
            if (a1 < 0 || a1 >= K || a2 <= 0) { ignored++; return false; }
            Fighter& f = F[a1]; int bi = blueAt[f.x][f.y];
            if (bi < 0) { ignored++; return false; }
            if (cmd == "fuel") { ll t = min({a2, gRem[bi], f.G - f.fuel}); if (t <= 0) { ignored++; return false; } gRem[bi] -= t; f.fuel += t; }
            else { ll t = min({a2, cRem[bi], f.C - f.miss}); if (t <= 0) { ignored++; return false; } cRem[bi] -= t; f.miss += t; }
            okCmds++;
        } else { ignored++; }
        return false;
    };
    bool pending = false;   // commands read since the last OK
    while (frames < MAXFRAMES && !eof) {
        line.clear();
        while (true) {
            c = fgetc(fo);
            if (c == EOF) { eof = true; break; }
            if (++bytes > MAXBYTES) { eof = true; break; }
            if (c == '\n') break;
            if (line.size() <= MAXLINE + 8) line.push_back((char)c);   // overlong lines are kept truncated (they will be rejected)
        }
        if (eof && line.empty()) break;
        if (process(line)) { frames++; for (auto& f : F) f.moved = false; pending = false; }
        else pending = true;
    }
    if (pending && frames < MAXFRAMES) { /* trailing commands without a final OK were executed as a last frame */ }
    double P;
    if (W <= 0) P = 0;
    else {
        double Plow = 100.0 * (double)V / (double)W;
        if (Plow <= 60.0) P = max(0.0, Plow);
        else { double a = 0.6 * (double)W; P = min(100.0, 60.0 + log((double)V / a)); }
    }
    char buf[300]; snprintf(buf, sizeof buf, "V=%lld W=%lld frames=%d ok_cmds=%lld ignored=%lld", V, W, frames, okCmds, ignored);
    finish(P, buf);
}
