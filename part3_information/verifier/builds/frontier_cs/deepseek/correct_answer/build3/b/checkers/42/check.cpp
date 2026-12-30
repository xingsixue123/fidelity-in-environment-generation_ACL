#include <bits/stdc++.h>
using namespace std;

static void done(double p) {
    if (!isfinite(p)) p = 0;
    p = max(0.0, min(100.0, p));
    cout << "POINTS " << fixed << setprecision(12) << p << "\n";
}

struct Tok {
    ifstream &f;
    explicit Tok(ifstream &x) : f(x) {}
    bool next(string &s) { return bool(f >> s); }
    bool number(double &v) {
        string s;
        if (!next(s)) return false;
        char *end = nullptr;
        errno = 0;
        v = strtod(s.c_str(), &end);
        if (end == s.c_str() || *end != '\0') return false;
        return isfinite(v);
    }
};

struct Sq {
    double x, y, c, s, h;
};

static bool disjointPair(const Sq &A, const Sq &B) {
    const double EPS = 1e-7;
    double dx = B.x - A.x, dy = B.y - A.y;
    double axes[4][2] = {
        {A.c, A.s}, {-A.s, A.c}, {B.c, B.s}, {-B.s, B.c}
    };
    for (auto &ax : axes) {
        double nx = ax[0], ny = ax[1];
        double d = fabs(dx * nx + dy * ny);
        double ra = 0.5 * (fabs(A.c * nx + A.s * ny) + fabs(-A.s * nx + A.c * ny));
        double rb = 0.5 * (fabs(B.c * nx + B.s * ny) + fabs(-B.s * nx + B.c * ny));
        if (d + EPS >= ra + rb) return true;
    }
    return false;
}

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 3) { done(0); return 0; }
    ifstream in(argv[1]), out(argv[2]);
    ifstream ref(argc >= 4 ? argv[3] : "");
    int n;
    if (!(in >> n) || n < 1 || n > 100000) { done(0); return 0; }
    Tok tk(out);
    double L;
    if (!tk.number(L) || L < 0 || L > 1e9) { done(0); return 0; }
    vector<Sq> v(n);
    const double PI = acos(-1.0);
    const double EPS = 1e-7;
    for (int i = 0; i < n; ++i) {
        double x, y, a;
        if (!tk.number(x) || !tk.number(y) || !tk.number(a)) { done(0); return 0; }
        if (!(a >= 0.0 && a < 180.0)) { done(0); return 0; }
        double rad = a * PI / 180.0;
        double c = cos(rad), s = sin(rad);
        double h = 0.5 * (fabs(c) + fabs(s));
        if (x - h < -EPS || x + h > L + EPS || y - h < -EPS || y + h > L + EPS) {
            done(0); return 0;
        }
        v[i] = {x, y, c, s, h};
    }
    string extra;
    if (tk.next(extra)) { done(0); return 0; }

    const double CELL = sqrt(2.0) * (1.0 + 1e-12);
    unordered_map<unsigned long long, vector<int>> grid;
    grid.reserve((size_t)n * 8 + 16);
    for (int i = 0; i < n; ++i) {
        int x0 = (int)floor((v[i].x - v[i].h) / CELL);
        int x1 = (int)floor((v[i].x + v[i].h) / CELL);
        int y0 = (int)floor((v[i].y - v[i].h) / CELL);
        int y1 = (int)floor((v[i].y + v[i].h) / CELL);
        for (int gx = x0; gx <= x1; ++gx) {
            for (int gy = y0; gy <= y1; ++gy) {
                unsigned long long key = ((unsigned long long)(unsigned)gx << 32) | (unsigned)gy;
                grid[key].push_back(i);
            }
        }
    }
    for (auto &kv : grid) {
        auto &vec = kv.second;
        for (size_t a = 0; a < vec.size(); ++a) {
            for (size_t b = a + 1; b < vec.size(); ++b) {
                if (!disjointPair(v[vec[a]], v[vec[b]])) { done(0); return 0; }
            }
        }
    }

    long long rt = llround(sqrt((double)n));
    bool square = (rt * rt == n);
    double p;
    if (square) {
        p = (L <= (double)rt + 1e-12) ? 100.0 : 0.0;
    } else {
        double sn = 0;
        if (ref) {
            string tok;
            if (ref >> tok) {
                char *end = nullptr;
                sn = strtod(tok.c_str(), &end);
                if (end == tok.c_str() || *end != '\0' || !isfinite(sn) || sn <= 0) sn = 0;
            }
        }
        if (sn <= 0) sn = ceil(sqrt((double)n));
        if (L == 0) p = 100.0;
        else {
            double low = 60.0 * sn / L;
            if (low <= 60.0) p = max(0.0, low);
            else {
                double r = sn / L;
                p = 60.0 + log(r);
            }
        }
    }
    done(p);
    return 0;
}
