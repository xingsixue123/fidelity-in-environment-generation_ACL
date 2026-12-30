#include <bits/stdc++.h>
using namespace std;

static bool readNumbers(const string &path, vector<double> &out, size_t maxCount) {
    FILE *f = fopen(path.c_str(), "rb");
    if (!f) return false;
    out.clear();
    char buf[1 << 16];
    size_t nread;
    string tok;
    auto flush = [&]() -> bool {
        if (tok.empty()) return true;
        if (out.size() >= maxCount) return false;
        char *end = nullptr;
        errno = 0;
        double v = strtod(tok.c_str(), &end);
        if (errno != 0 || end == tok.c_str() || *end != '\0') return false;
        out.push_back(v);
        tok.clear();
        return true;
    };
    while ((nread = fread(buf, 1, sizeof(buf), f)) > 0) {
        for (size_t i = 0; i < nread; ++i) {
            unsigned char c = (unsigned char)buf[i];
            if (isspace(c)) { if (!flush()) { fclose(f); return false; } }
            else { if (tok.size() > 200) { fclose(f); return false; } tok.push_back((char)c); }
        }
    }
    bool ok = flush();
    fclose(f);
    return ok;
}

struct Sq {
    double cx, cy;
    double px[4], py[4];
    double ux, uy, vx, vy;
};

static pair<double,double> project(const Sq &s, double ax, double ay) {
    double lo = 1e300, hi = -1e300;
    for (int i = 0; i < 4; ++i) {
        double d = s.px[i] * ax + s.py[i] * ay;
        lo = min(lo, d); hi = max(hi, d);
    }
    return {lo, hi};
}

static bool separated(const Sq &a, const Sq &b) {
    const double eps = 1e-7;
    double axes[4][2] = {{a.ux,a.uy},{a.vx,a.vy},{b.ux,b.uy},{b.vx,b.vy}};
    for (auto &ax : axes) {
        auto A = project(a, ax[0], ax[1]);
        auto B = project(b, ax[0], ax[1]);
        double overlap = min(A.second, B.second) - max(A.first, B.first);
        if (overlap <= eps) return true;
    }
    return false;
}

static long long isqrtll(long long n) {
    long long r = (long long)sqrtl((long double)n);
    while ((r + 1) * (r + 1) <= n) ++r;
    while (r * r > n) --r;
    return r;
}

int main(int argc, char **argv) {
    if (argc < 4) { printf("POINTS 0\n"); return 0; }
    vector<double> in;
    if (!readNumbers(argv[1], in, 1) || in.empty()) { printf("POINTS 0\n"); return 0; }
    long long n = (long long)llround(in[0]);
    if (n < 1 || n > 100000) { printf("POINTS 0\n"); return 0; }

    vector<double> out;
    if (!readNumbers(argv[2], out, (size_t)(1 + 3 * n))) { printf("POINTS 0\n"); return 0; }
    if ((long long)out.size() != 1 + 3 * n) { printf("POINTS 0\n"); return 0; }
    double L = out[0];
    if (!isfinite(L) || L < 0.0) { printf("POINTS 0\n"); return 0; }
    if (L > 1e9) { printf("POINTS 0\n"); return 0; }

    const double PI = acos(-1.0);
    vector<Sq> sq((size_t)n);
    double eps = 1e-7;
    for (long long i = 0; i < n; ++i) {
        double x = out[(size_t)(1 + 3*i)];
        double y = out[(size_t)(2 + 3*i)];
        double ang = out[(size_t)(3 + 3*i)];
        if (!isfinite(x) || !isfinite(y) || !isfinite(ang)) { printf("POINTS 0\n"); return 0; }
        if (ang < -1e-9 || ang >= 180.0) { printf("POINTS 0\n"); return 0; }
        double th = ang * PI / 180.0;
        double co = cos(th), si = sin(th);
        Sq &s = sq[(size_t)i];
        s.cx = x; s.cy = y;
        s.ux = co; s.uy = si;
        s.vx = -si; s.vy = co;
        double lx[4] = {-0.5, 0.5, 0.5, -0.5};
        double ly[4] = {-0.5, -0.5, 0.5, 0.5};
        for (int t = 0; t < 4; ++t) {
            s.px[t] = x + co*lx[t] - si*ly[t];
            s.py[t] = y + si*lx[t] + co*ly[t];
            if (s.px[t] < -eps || s.px[t] > L + eps || s.py[t] < -eps || s.py[t] > L + eps)
                { printf("POINTS 0\n"); return 0; }
        }
    }

    const double CELL = sqrt(2.0) + 1e-6;
    unordered_map<long long, vector<int>> grid;
    grid.reserve((size_t)n * 2 + 10);
    auto keyOf = [&](long long gx, long long gy) -> long long {
        return gx * 4000003LL + gy;
    };
    for (long long i = 0; i < n; ++i) {
        long long gx = (long long)floor(sq[(size_t)i].cx / CELL);
        long long gy = (long long)floor(sq[(size_t)i].cy / CELL);
        for (long long dx = -1; dx <= 1; ++dx) {
            for (long long dy = -1; dy <= 1; ++dy) {
                auto it = grid.find(keyOf(gx + dx, gy + dy));
                if (it == grid.end()) continue;
                for (int j : it->second) {
                    if (!separated(sq[(size_t)i], sq[(size_t)j])) { printf("POINTS 0\n"); return 0; }
                }
            }
        }
        grid[keyOf(gx, gy)].push_back((int)i);
    }

    long long r = isqrtll(n);
    double P;
    if (r * r == n) {
        double target = sqrt((double)n);
        P = (L <= target + 1e-12) ? 100.0 : 0.0;
    } else {
        vector<double> ref;
        double s = 0.0;
        if (readNumbers(argv[3], ref, 1) && !ref.empty()) s = ref[0];
        if (!(s > 0.0) || !isfinite(s)) { printf("POINTS 0\n"); return 0; }
        if (L <= 0.0) P = 100.0;
        else {
            double low = 60.0 * s / L;
            if (low <= 60.0) P = low;
            else P = min(100.0, 60.0 + log(s / L));
        }
    }
    if (!(P >= 0.0)) P = 0.0;
    if (P > 100.0) P = 100.0;
    printf("POINTS %.10f\n", P);
    return 0;
}
