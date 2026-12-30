// Checker for 210 "Military Exercise (blue side)": simulates the per-frame command stream and scores the value of destroyed red bases.
// usage: check <input> <output> <reference>   (reference unused: W = total value of all red bases is computed from the input)
#include <bits/stdc++.h>
using namespace std;
typedef long long ll;

static void finish(double pts, const string& msg) {
    if (!(pts >= 0)) pts = 0;
    if (pts > 100) pts = 100;
    printf("%s\nPOINTS %.6f\n", msg.c_str(), pts);
    exit(0);
}
struct Base { int x, y; ll g, c, d, v; bool destroyed = false; ll hit = 0; };
struct Fighter { int x, y; ll G, C, fuel = 0, miss = 0; };

int main(int argc, char** argv) {
    if (argc < 3) { printf("POINTS 0\n"); return 0; }
    // ---- read input ----
    ifstream fin(argv[1]);
    if (!fin) finish(0, "cannot open input");
    int n, m;
    fin >> n >> m;
    vector<string> grid(n);
    for (int i = 0; i < n; i++) fin >> grid[i];
    auto readBases = [&](vector<Base>& v) {
        int N; fin >> N; v.resize(N);
        for (auto& b : v) fin >> b.x >> b.y >> b.g >> b.c >> b.d >> b.v;
    };
    vector<Base> blue, red;
    readBases(blue); readBases(red);
    int k; fin >> k;
    vector<Fighter> F(k);
    for (auto& f : F) fin >> f.x >> f.y >> f.G >> f.C;
    if (!fin) finish(0, "bad input");
    vector<int> blueAt(n * m, -1), redAt(n * m, -1);
    for (int i = 0; i < (int)blue.size(); i++) blueAt[blue[i].x * m + blue[i].y] = i;
    for (int i = 0; i < (int)red.size(); i++) redAt[red[i].x * m + red[i].y] = i;
    ll W = 0;
    for (auto& r : red) W += r.v;
    if (W <= 0) finish(0, "no value on the map");

    // ---- read output ----
    string out;
    {
        FILE* f = fopen(argv[2], "rb");
        if (!f) finish(0, "cannot open output");
        char buf[1 << 16]; size_t kk;
        while ((kk = fread(buf, 1, sizeof buf, f)) > 0) { out.append(buf, kk); if (out.size() > (64u << 20)) break; }
        fclose(f);
        if (out.size() > (64u << 20)) finish(0, "output too large");
    }
    const int MAXF = 15000;
    int frame = 0;
    const int dx[4] = {-1, 1, 0, 0}, dy[4] = {0, 0, -1, 1};
    vector<char> movedThisFrame(k, 0);
    ll V = 0;
    int pendingCmds = 0;
    size_t pos = 0;
    auto parseInt = [](const string& s, ll& v) -> bool {
        if (s.empty() || s.size() > 18) return false;
        size_t i = 0; bool neg = false;
        if (s[0] == '-') { neg = true; i = 1; }
        if (i >= s.size()) return false;
        ll r = 0;
        for (; i < s.size(); i++) { if (s[i] < '0' || s[i] > '9') return false; r = r * 10 + (s[i] - '0'); }
        v = neg ? -r : r;
        return true;
    };
    auto exec = [&](const vector<string>& t) {
        if (t.empty()) return;
        ll id, a, b;
        if (t[0] == "move" && t.size() == 3 && parseInt(t[1], id) && parseInt(t[2], a)) {
            if (id < 0 || id >= k || a < 0 || a > 3) return;
            Fighter& f = F[id];
            if (movedThisFrame[id]) return;
            if (f.fuel < 1) return;
            int nx = f.x + dx[a], ny = f.y + dy[a];
            if (nx < 0 || nx >= n || ny < 0 || ny >= m) return;
            int r = redAt[nx * m + ny];
            if (r >= 0 && !red[r].destroyed) return;
            f.x = nx; f.y = ny; f.fuel--; movedThisFrame[id] = 1;
        } else if (t[0] == "attack" && t.size() == 4 && parseInt(t[1], id) && parseInt(t[2], a) && parseInt(t[3], b)) {
            if (id < 0 || id >= k || a < 0 || a > 3 || b < 0) return;
            Fighter& f = F[id];
            int nx = f.x + dx[a], ny = f.y + dy[a];
            if (nx < 0 || nx >= n || ny < 0 || ny >= m) return;
            int r = redAt[nx * m + ny];
            if (r < 0 || red[r].destroyed) return;
            if (f.miss < b) return;
            f.miss -= b;
            red[r].hit += b;
            if (red[r].hit >= red[r].d) { red[r].destroyed = true; V += red[r].v; }
        } else if ((t[0] == "fuel" || t[0] == "missile") && t.size() == 3 && parseInt(t[1], id) && parseInt(t[2], a)) {
            if (id < 0 || id >= k || a < 0) return;
            Fighter& f = F[id];
            int bi = blueAt[f.x * m + f.y];
            if (bi < 0) return;
            if (t[0] == "fuel") {
                ll amt = min({a, blue[bi].g, f.G - f.fuel});
                if (amt > 0) { f.fuel += amt; blue[bi].g -= amt; }
            } else {
                ll amt = min({a, blue[bi].c, f.C - f.miss});
                if (amt > 0) { f.miss += amt; blue[bi].c -= amt; }
            }
        }
        // anything else: malformed / unknown -> ignored
    };
    while (pos < out.size() && frame < MAXF) {
        size_t e = out.find('\n', pos);
        if (e == string::npos) e = out.size();
        string line = out.substr(pos, e - pos);
        pos = e + 1;
        vector<string> t;
        {
            istringstream is(line); string w;
            while (is >> w) t.push_back(w);
        }
        if (t.empty()) continue;
        if (t.size() == 1 && t[0] == "OK") {
            frame++; fill(movedThisFrame.begin(), movedThisFrame.end(), 0); pendingCmds = 0;
            continue;
        }
        exec(t);
        pendingCmds++;
    }
    double Plow = 100.0 * (double)V / (double)W, P;
    if (Plow <= 60.0) P = max(0.0, Plow);
    else {
        double a = 0.6 * (double)W, r = (double)V / a;
        P = min(100.0, 60.0 + log(r));
    }
    char msg[160];
    snprintf(msg, sizeof msg, "V=%lld W=%lld frames=%d", V, W, frame);
    finish(P, msg);
}
