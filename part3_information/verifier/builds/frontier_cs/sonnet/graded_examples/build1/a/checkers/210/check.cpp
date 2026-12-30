// Checker for problem 210 (Military exercise, blue side).  usage: check <input> <output> <reference>
#include <bits/stdc++.h>
using namespace std;
typedef long long ll;

static void finish(double pts, const char* msg) {
    if (!(pts >= 0)) pts = 0;
    if (pts > 100) pts = 100;
    printf("%s\nPOINTS %.6f\n", msg, pts);
    exit(0);
}
static string slurp(const char* path, size_t cap) {
    string s;
    FILE* f = fopen(path, "rb");
    if (!f) return s;
    char buf[1 << 16];
    size_t n;
    while ((n = fread(buf, 1, sizeof buf, f)) > 0) {
        s.append(buf, n);
        if (s.size() > cap) break;
    }
    fclose(f);
    return s;
}
static bool toInt(const string& t, ll& v) {
    if (t.empty() || t.size() > 17) return false;
    size_t k = 0;
    bool neg = false;
    if (t[0] == '-' || t[0] == '+') { neg = t[0] == '-'; k = 1; }
    if (k == t.size()) return false;
    ll r = 0;
    for (size_t i = k; i < t.size(); i++) {
        if (!isdigit((unsigned char)t[i])) return false;
        r = r * 10 + (t[i] - '0');
    }
    v = neg ? -r : r;
    return true;
}

struct Red { int d; ll v; ll recv; bool dead; };

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    string in = slurp(argv[1], 1 << 27);
    istringstream is2(in);
    int n, m, nb;
    is2 >> n >> m;
    vector<string> grid(n);
    for (int i = 0; i < n; i++) is2 >> grid[i];
    is2 >> nb;
    vector<ll> bx(nb), by(nb), bg(nb), bc(nb), bd(nb), bv(nb);
    for (int i = 0; i < nb; i++) is2 >> bx[i] >> by[i] >> bg[i] >> bc[i] >> bd[i] >> bv[i];
    int nr;
    is2 >> nr;
    vector<ll> rx(nr), ry(nr), rg(nr), rc(nr), rd(nr), rv(nr);
    for (int i = 0; i < nr; i++) is2 >> rx[i] >> ry[i] >> rg[i] >> rc[i] >> rd[i] >> rv[i];
    int k;
    is2 >> k;
    vector<ll> fx(k), fy(k), fG(k), fC(k);
    for (int i = 0; i < k; i++) is2 >> fx[i] >> fy[i] >> fG[i] >> fC[i];

    // state
    vector<int> blueId(n * m, -1), redId(n * m, -1);
    vector<ll> supF(nb), supM(nb);
    for (int i = 0; i < nb; i++) {
        blueId[bx[i] * m + by[i]] = i;
        supF[i] = bg[i];
        supM[i] = bc[i];
    }
    vector<Red> reds(nr);
    double W = 0;
    for (int i = 0; i < nr; i++) {
        redId[rx[i] * m + ry[i]] = i;
        reds[i] = {(int)rd[i], rv[i], 0, false};
        W += (double)rv[i];
    }
    vector<int> px(k), py(k);
    vector<ll> fuel(k, 0), mis(k, 0);
    for (int i = 0; i < k; i++) { px[i] = (int)fx[i]; py[i] = (int)fy[i]; }
    const int DX[4] = {-1, 1, 0, 0}, DY[4] = {0, 0, -1, 1};
    ll V = 0;

    string out = slurp(argv[2], (size_t)64 << 20);
    int frames = 0;
    vector<char> moved(k, 0);
    bool pending = false;  // commands seen since last OK
    size_t pos = 0, L = out.size();
    while (pos < L && frames < 15000) {
        size_t e = out.find('\n', pos);
        if (e == string::npos) e = L;
        string line = out.substr(pos, e - pos);
        pos = e + 1;
        vector<string> w;
        {
            istringstream ls(line);
            string t;
            while (ls >> t) w.push_back(t);
        }
        if (w.empty()) continue;
        if (w.size() == 1 && w[0] == "OK") {
            frames++;
            fill(moved.begin(), moved.end(), 0);
            pending = false;
            continue;
        }
        pending = true;
        ll a, b, c;
        if (w[0] == "move" && w.size() == 3 && toInt(w[1], a) && toInt(w[2], b)) {
            if (a < 0 || a >= k || b < 0 || b > 3) continue;
            int i = (int)a;
            if (moved[i] || fuel[i] < 1) continue;
            int nx = px[i] + DX[b], ny = py[i] + DY[b];
            if (nx < 0 || nx >= n || ny < 0 || ny >= m) continue;
            int r = redId[nx * m + ny];
            if (r >= 0 && !reds[r].dead) continue;
            px[i] = nx; py[i] = ny;
            fuel[i]--;
            moved[i] = 1;
        } else if (w[0] == "attack" && w.size() == 4 && toInt(w[1], a) && toInt(w[2], b) && toInt(w[3], c)) {
            if (a < 0 || a >= k || b < 0 || b > 3 || c < 1) continue;
            int i = (int)a;
            if (mis[i] < c) continue;
            int nx = px[i] + DX[b], ny = py[i] + DY[b];
            if (nx < 0 || nx >= n || ny < 0 || ny >= m) continue;
            int r = redId[nx * m + ny];
            if (r < 0 || reds[r].dead) continue;
            mis[i] -= c;
            reds[r].recv += c;
            if (reds[r].recv >= reds[r].d) { reds[r].dead = true; V += reds[r].v; }
        } else if ((w[0] == "fuel" || w[0] == "missile") && w.size() == 3 && toInt(w[1], a) && toInt(w[2], c)) {
            if (a < 0 || a >= k || c < 1) continue;
            int i = (int)a;
            int bi = blueId[px[i] * m + py[i]];
            if (bi < 0) continue;
            if (w[0] == "fuel") {
                ll amt = min({c, supF[bi], fG[i] - fuel[i]});
                if (amt > 0) { supF[bi] -= amt; fuel[i] += amt; }
            } else {
                ll amt = min({c, supM[bi], fC[i] - mis[i]});
                if (amt > 0) { supM[bi] -= amt; mis[i] += amt; }
            }
        }
        // anything else: malformed / unknown -> ignored
    }
    (void)pending;
    double P;
    if (W <= 0) P = 0;
    else {
        double Plow = 100.0 * (double)V / W;
        if (Plow <= 60.0) P = Plow;
        else {
            double r = (double)V / (0.6 * W);
            P = min(100.0, 60.0 + log(r));
        }
    }
    fprintf(stderr, "V=%lld W=%.0f frames=%d\n", V, W, frames);
    finish(P, "ok");
}
