// Checker for problem 42: pack n unit squares (rotations allowed) in a square container [0,L]^2.
// usage: check <input> <contestant_output> <reference_file>
// Prints "POINTS x" as the last line.
#include <bits/stdc++.h>
using namespace std;
typedef long long ll;

static const double EPS = 1e-7;

static void finish(double pts, const char* why = nullptr) {
    if (!(pts >= 0)) pts = 0;
    if (pts > 100) pts = 100;
    if (why) printf("# %s\n", why);
    printf("POINTS %.12f\n", pts);
    exit(0);
}

static bool readFile(const char* path, string& out, size_t cap) {
    FILE* f = fopen(path, "rb");
    if (!f) return false;
    out.clear();
    char buf[1 << 16];
    size_t r;
    while ((r = fread(buf, 1, sizeof buf, f)) > 0) {
        out.append(buf, r);
        if (out.size() > cap) { fclose(f); return false; }
    }
    fclose(f);
    return true;
}

// number token: only chars [0-9+-.eE], whole token consumed by strtod, finite.
static bool parseNum(const char* b, const char* e, double& v) {
    size_t len = e - b;
    if (len == 0 || len > 1000) return false;
    char tmp[1008];
    for (size_t i = 0; i < len; i++) {
        char c = b[i];
        if (!((c >= '0' && c <= '9') || c == '+' || c == '-' || c == '.' || c == 'e' || c == 'E')) return false;
        tmp[i] = c;
    }
    tmp[len] = 0;
    char* endp = nullptr;
    errno = 0;
    v = strtod(tmp, &endp);
    if (endp != tmp + len) return false;
    if (!std::isfinite(v)) return false;
    return true;
}

// --- reference side length s(n) (fallback if reference file is empty) ---
static double baseS(int n) {
    // best known side lengths of n unit squares in a square (n<=100). Used only as a fallback;
    // the normal path reads the value from the reference file.
    static const double tab[][2] = {
        {5, 2.7071067811865475}, {10, 3.7071067811865475}, {17, 4.6756}, {19, 4.885618083164127},
        {26, 5.621320343559642}, {28, 5.82842712474619}, {29, 5.9344}, {44, 7.0}, {55, 7.9871},
        {66, 8.7071067812}, {67, 8.7071067812}, {68, 8.8284396}, {74, 9.0}, {85, 9.8284271248}, {89, 10.0}};
    for (auto& t : tab) if ((int)t[0] == n) return t[1];
    return ceil(sqrt((double)n) - 1e-12);
}
static bool isSquare(ll n, ll& r) {
    r = (ll)llround(sqrt((double)n));
    while (r * r > n) r--;
    while ((r + 1) * (r + 1) <= n) r++;
    return r * r == n;
}
static double refS(ll n) {
    if (n <= 100) {
        ll r; if (isSquare(n, r)) return (double)r;
        return baseS((int)n);
    }
    ll m = (n + 3) / 4;
    ll r;
    if (isSquare(m, r) && m <= 100) return 2.0 * (double)r;
    return 2.0 * refS(m);
}

struct Sq { double x, y, ux, uy; }; // center, unit vector u=(cos,sin); v=(-sin,cos)

int main(int argc, char** argv) {
    if (argc < 4) finish(0, "usage");
    string inp;
    if (!readFile(argv[1], inp, 1 << 20)) finish(0, "cannot read input");
    long long n = 0;
    {
        const char* p = inp.c_str();
        n = atoll(p);
        if (n < 1) finish(0, "bad input");
    }
    string out;
    if (!readFile(argv[2], out, (size_t)64 << 20)) finish(0, "output unreadable or too large");

    // reference
    double s = -1;
    {
        string rf;
        if (readFile(argv[3], rf, 1 << 16)) {
            const char* p = rf.c_str();
            char* e = nullptr;
            double v = strtod(p, &e);
            if (e != p && std::isfinite(v) && v > 0) s = v;
        }
        if (s < 0) s = refS(n);
    }

    // tokenise
    size_t pos = 0, sz = out.size();
    auto nextTok = [&](const char*& b, const char*& e) -> bool {
        while (pos < sz && (out[pos] == ' ' || out[pos] == '\n' || out[pos] == '\r' || out[pos] == '\t')) pos++;
        if (pos >= sz) return false;
        size_t st = pos;
        while (pos < sz && !(out[pos] == ' ' || out[pos] == '\n' || out[pos] == '\r' || out[pos] == '\t')) pos++;
        b = out.data() + st; e = out.data() + pos;
        return true;
    };
    const char *b, *e;
    double L;
    if (!nextTok(b, e) || !parseNum(b, e, L)) finish(0, "bad L");
    if (!(L > 0)) finish(0, "L must be positive");
    vector<Sq> sq(n);
    vector<double> hh(n);
    for (ll i = 0; i < n; i++) {
        double v[3];
        for (int k = 0; k < 3; k++) {
            if (!nextTok(b, e) || !parseNum(b, e, v[k])) finish(0, "bad or missing number");
        }
        double a = v[2];
        if (!(a >= 0 && a < 180)) finish(0, "angle out of [0,180)");
        double th = a * M_PI / 180.0;
        double c = cos(th), sn = sin(th);
        sq[i].x = v[0]; sq[i].y = v[1]; sq[i].ux = c; sq[i].uy = sn;
        double h = 0.5 * (fabs(c) + fabs(sn));
        hh[i] = h;
        // containment
        double viol = max(max(h - v[0], v[0] + h - L), max(h - v[1], v[1] + h - L));
        if (!(viol <= EPS)) finish(0, "square outside container");
    }
    if (nextTok(b, e)) finish(0, "extra tokens after output");

    // score as function of L (validity checked below)
    double pts;
    {
        ll r;
        if (isSquare(n, r)) {
            pts = (L <= sqrt((double)n) + 1e-12) ? 100.0 : 0.0;
        } else {
            double Lx = 60.0 * s / L;
            if (Lx <= 60.0) pts = Lx;
            else pts = min(100.0, 60.0 + log(s / L));
        }
    }
    if (L > 1e15) finish(0, "L absurdly large");

    // overlap check via grid
    const double CS = 1.5;
    vector<array<ll, 3>> cells(n);
    for (ll i = 0; i < n; i++) {
        ll cx = (ll)floor(sq[i].x / CS), cy = (ll)floor(sq[i].y / CS);
        cells[i] = {cx, cy, i};
    }
    sort(cells.begin(), cells.end());
    auto lowerCell = [&](ll cx, ll cy) {
        array<ll, 3> key = {cx, cy, -1};
        return lower_bound(cells.begin(), cells.end(), key) - cells.begin();
    };
    for (ll t = 0; t < n; t++) {
        ll i = cells[t][2];
        ll cx = cells[t][0], cy = cells[t][1];
        const Sq& A = sq[i];
        for (int dx = -1; dx <= 1; dx++)
            for (int dy = -1; dy <= 1; dy++) {
                ll q = lowerCell(cx + dx, cy + dy);
                for (; q < n && cells[q][0] == cx + dx && cells[q][1] == cy + dy; q++) {
                    ll j = cells[q][2];
                    if (j <= i) continue;
                    const Sq& B = sq[j];
                    double ddx = B.x - A.x, ddy = B.y - A.y;
                    if (ddx * ddx + ddy * ddy > 2.0 + 1e-6) continue; // circumradii sum = sqrt2
                    // axes: u_A, v_A, u_B, v_B
                    double Aux = A.ux, Auy = A.uy, Avx = -A.uy, Avy = A.ux;
                    double Bux = B.ux, Buy = B.uy, Bvx = -B.uy, Bvy = B.ux;
                    double best = -1e18;
                    // axis u_A
                    {
                        double d = fabs(ddx * Aux + ddy * Auy);
                        double r = 0.5 * (fabs(Aux * Bux + Auy * Buy) + fabs(Aux * Bvx + Auy * Bvy));
                        best = max(best, d - 0.5 - r);
                    }
                    {
                        double d = fabs(ddx * Avx + ddy * Avy);
                        double r = 0.5 * (fabs(Avx * Bux + Avy * Buy) + fabs(Avx * Bvx + Avy * Bvy));
                        best = max(best, d - 0.5 - r);
                    }
                    {
                        double d = fabs(ddx * Bux + ddy * Buy);
                        double r = 0.5 * (fabs(Bux * Aux + Buy * Auy) + fabs(Bux * Avx + Buy * Avy));
                        best = max(best, d - 0.5 - r);
                    }
                    {
                        double d = fabs(ddx * Bvx + ddy * Bvy);
                        double r = 0.5 * (fabs(Bvx * Aux + Bvy * Auy) + fabs(Bvx * Avx + Bvy * Avy));
                        best = max(best, d - 0.5 - r);
                    }
                    if (best < -EPS) finish(0, "overlap");
                }
            }
    }
    printf("# valid: n=%lld L=%.12g reference=%.12g\n", n, L, s);
    finish(pts);
    return 0;
}
