#include <bits/stdc++.h>
using namespace std;

struct Sq { double cx, cy, ux, uy, hx, hy; };

static inline uint64_t cellkey(long long x, long long y) {
    return (uint64_t)(uint32_t)x << 32 | (uint32_t)y;
}

static bool separated(const Sq& a, const Sq& b, double eps) {
    double axes[4][2] = {
        {a.ux, a.uy}, {-a.uy, a.ux},
        {b.ux, b.uy}, {-b.uy, b.ux}
    };
    double dx = b.cx - a.cx, dy = b.cy - a.cy;
    for (auto& ax : axes) {
        double p = dx * ax[0] + dy * ax[1];
        double ea = 0.5 * (fabs(a.ux * ax[0] + a.uy * ax[1]) +
                           fabs(-a.uy * ax[0] + a.ux * ax[1]));
        double eb = 0.5 * (fabs(b.ux * ax[0] + b.uy * ax[1]) +
                           fabs(-b.uy * ax[0] + b.ux * ax[1]));
        if (ea + eb - fabs(p) <= eps) return true;
    }
    return false;
}

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 3) { cout << "POINTS 0\n"; return 0; }
    try {
        error_code ec; auto sz = filesystem::file_size(argv[2], ec);
        if (!ec && sz > 64ull * 1024 * 1024) { cout << "POINTS 0\n"; return 0; }
    } catch (...) {}

    ifstream in(argv[1]);
    long long n;
    if (!(in >> n) || n < 1) { cout << "POINTS 0\n"; return 0; }
    ifstream out(argv[2]);
    double L;
    if (!(out >> L) || !isfinite(L) || L < 0) { cout << "POINTS 0\n"; return 0; }
    if (L > 1e9) { cout << "POINTS 0\n"; return 0; } // valid or not, the score is zero

    vector<Sq> s(n);
    const double PI = acos(-1.0), EPS = 1e-7;
    for (long long i = 0; i < n; ++i) {
        double cx, cy, ang;
        if (!(out >> cx >> cy >> ang) || !isfinite(cx) || !isfinite(cy) || !isfinite(ang)) {
            cout << "POINTS 0\n"; return 0;
        }
        if (ang < 0.0 || ang >= 180.0) { cout << "POINTS 0\n"; return 0; }
        double rad = ang * PI / 180.0;
        double c = cos(rad), ss = sin(rad);
        double hx = 0.5 * (fabs(c) + fabs(ss));
        double hy = hx;
        if (cx - hx < -EPS || cx + hx > L + EPS ||
            cy - hy < -EPS || cy + hy > L + EPS) {
            cout << "POINTS 0\n"; return 0;
        }
        s[i] = {cx, cy, c, ss, hx, hy};
    }
    string extra;
    if (out >> extra) { cout << "POINTS 0\n"; return 0; }

    const double CELL = 1.0;
    unordered_map<uint64_t, vector<int>> grid;
    grid.reserve((size_t)n * 4 + 16);
    vector<int> cand;
    for (int i = 0; i < (int)n; ++i) {
        long long x0 = (long long)floor(s[i].cx - s[i].hx);
        long long x1 = (long long)floor(s[i].cx + s[i].hx);
        long long y0 = (long long)floor(s[i].cy - s[i].hy);
        long long y1 = (long long)floor(s[i].cy + s[i].hy);
        cand.clear();
        for (long long x = x0; x <= x1; ++x) {
            for (long long y = y0; y <= y1; ++y) {
                auto it = grid.find(cellkey(x, y));
                if (it != grid.end()) {
                    cand.insert(cand.end(), it->second.begin(), it->second.end());
                }
            }
        }
        sort(cand.begin(), cand.end());
        cand.erase(unique(cand.begin(), cand.end()), cand.end());
        for (int j : cand) {
            if (!separated(s[i], s[j], EPS)) { cout << "POINTS 0\n"; return 0; }
        }
        for (long long x = x0; x <= x1; ++x) {
            for (long long y = y0; y <= y1; ++y) {
                grid[cellkey(x, y)].push_back(i);
            }
        }
    }

    long long q = (long long)llround(sqrt((long double)n));
    bool square = (q * q == n);
    long double P;
    if (square) {
        long double target = sqrtl((long double)n);
        P = ((long double)L <= target + 1e-12L ? 100.0L : 0.0L);
    } else {
        long double ref = 0.0L;
        ifstream rf(argv[3]);
        if (!(rf >> ref) || !(ref > 0)) { cout << "POINTS 0\n"; return 0; }
        long double low = 60.0L * ref / (long double)L;
        if (low <= 60.0L) P = max((long double)0.0, low);
        else {
            long double r = ref / (long double)L;
            P = min((long double)100.0, 60.0L + logl(r));
        }
    }
    P = max((long double)0.0, min((long double)100.0, P));
    cout.setf(ios::fixed); cout << setprecision(10) << "POINTS " << (double)P << "\n";
    return 0;
}
