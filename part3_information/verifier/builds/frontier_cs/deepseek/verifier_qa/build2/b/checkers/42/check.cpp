#include <bits/stdc++.h>
using namespace std;

static const long long MAX_BYTES = 64LL * 1024 * 1024;

static bool readAll(const string& path, string& out) {
    ifstream f(path, ios::binary);
    if (!f) return false;
    f.seekg(0, ios::end);
    long long sz = (long long)f.tellg();
    if (sz < 0 || sz > MAX_BYTES) return false;
    f.seekg(0, ios::beg);
    out.resize((size_t)sz);
    if (sz > 0) f.read(&out[0], sz);
    return (bool)f;
}

static vector<string> splitWs(const string& s, size_t maxTokens) {
    vector<string> r;
    size_t i = 0, n = s.size();
    while (i < n) {
        while (i < n && (unsigned char)s[i] <= ' ') ++i;
        if (i >= n) break;
        size_t j = i;
        while (j < n && (unsigned char)s[j] > ' ') ++j;
        if (r.size() >= maxTokens) return {};
        r.emplace_back(s.substr(i, j - i));
        i = j;
    }
    return r;
}

static bool isIntTok(const string& s) {
    if (s.empty()) return false;
    size_t i = 0;
    if (s[0] == '-') {
        i = 1;
        if (i == s.size()) return false;
        if (s[i] == '0') return false;
    } else if (s[0] == '0') {
        return s.size() == 1;
    }
    for (size_t j = i; j < s.size(); ++j)
        if (s[j] < '0' || s[j] > '9') return false;
    return true;
}

static bool parseInt(const string& s, long long& v) {
    if (!isIntTok(s)) return false;
    bool neg = s[0] == '-';
    size_t i = neg ? 1 : 0;
    unsigned long long x = 0;
    const unsigned long long LIM = neg ? (unsigned long long)LLONG_MAX + 1ULL : (unsigned long long)LLONG_MAX;
    for (; i < s.size(); ++i) {
        unsigned d = (unsigned)(s[i] - '0');
        if (x > (LIM - d) / 10ULL) return false;
        x = x * 10ULL + d;
    }
    if (neg) v = (x == (unsigned long long)LLONG_MAX + 1ULL) ? LLONG_MIN : -(long long)x;
    else v = (long long)x;
    return true;
}

static bool parseReal(const string& s, double& out) {
    size_t i = 0, n = s.size();
    if (n == 0) return false;
    if (s[i] == '+' || s[i] == '-') ++i;
    bool db = false, da = false;
    while (i < n && s[i] >= '0' && s[i] <= '9') { db = true; ++i; }
    if (i < n && s[i] == '.') {
        ++i;
        while (i < n && s[i] >= '0' && s[i] <= '9') { da = true; ++i; }
    }
    if (!db && !da) return false;
    if (i < n && (s[i] == 'e' || s[i] == 'E')) {
        ++i;
        if (i < n && (s[i] == '+' || s[i] == '-')) ++i;
        bool ed = false;
        while (i < n && s[i] >= '0' && s[i] <= '9') { ed = true; ++i; }
        if (!ed) return false;
    }
    if (i != n) return false;
    char* endp = nullptr;
    errno = 0;
    double v = strtod(s.c_str(), &endp);
    if (endp != s.c_str() + s.size()) return false;
    if (!isfinite(v)) return false;
    out = v;
    return true;
}

static const double PI = acos(-1.0);

static double lookupS(long long n) {
    static const unordered_map<long long, double> tab = {
        {5, 2.7072}, {10, 3.7071067811865475}, {17, 4.6756},
        {19, 4.885618083164127}, {26, 5.621320343559643},
        {28, 5.82842712474619}, {29, 5.9344}, {44, 7.0},
        {55, 7.9871}, {66, 8.65685424949238},
        {67, 8.707106781186548}, {68, 8.822875655532295},
        {74, 9.0}, {85, 9.742640687119286}, {89, 9.949747468305834}
    };
    double factor = 1.0;
    while (n > 100) {
        factor *= 2.0;
        n = (n + 3) / 4;
    }
    auto it = tab.find(n);
    if (it != tab.end()) return factor * it->second;
    // Only reachable for an n <= 100 not present in the supplied table,
    // e.g. the illustrative sample n=11.  Use the unit-grid baseline.
    return factor * sqrt((double)n);
}

struct Cell {
    long long x, y;
    bool operator==(Cell const& o) const { return x == o.x && y == o.y; }
};
struct CellHash {
    size_t operator()(Cell const& c) const noexcept {
        uint64_t h = (uint64_t)c.x * 0x9E3779B97F4A7C15ULL;
        h ^= (uint64_t)c.y + 0x9E3779B97F4A7C15ULL + (h << 6) + (h >> 2);
        return (size_t)h;
    }
};

static long long cellIndex(double v) {
    long double q = (long double)v / 2.0L;
    const long double LIM = 4.0e18L;
    if (q > LIM) return (long long)4.0e18L;
    if (q < -LIM) return -(long long)4.0e18L;
    return (long long)floorl(q);
}

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    try {
        if (argc < 3) { printf("POINTS 0.0000000000\n"); return 0; }
        string inpath = argv[1], outpath = argv[2];
        string inData, outData;
        if (!readAll(inpath, inData) || !readAll(outpath, outData)) {
            printf("POINTS 0.0000000000\n"); return 0;
        }
        auto it = splitWs(inData, 64);
        if (it.size() != 1) { printf("POINTS 0.0000000000\n"); return 0; }
        long long n;
        if (!parseInt(it[0], n) || n < 1 || n > 100000) {
            printf("POINTS 0.0000000000\n"); return 0;
        }
        auto ot = splitWs(outData, 400000);
        if (ot.size() != (size_t)(1 + 3 * n)) {
            printf("POINTS 0.0000000000\n"); return 0;
        }
        double L;
        if (!parseReal(ot[0], L)) { printf("POINTS 0.0000000000\n"); return 0; }

        vector<double> cx(n), cy(n), ux(n), uy(n), vx(n), vy(n), hh(n);
        for (long long i = 0; i < n; ++i) {
            double x, y, a;
            if (!parseReal(ot[1 + 3 * i], x) ||
                !parseReal(ot[2 + 3 * i], y) ||
                !parseReal(ot[3 + 3 * i], a)) {
                printf("POINTS 0.0000000000\n"); return 0;
            }
            if (!(a >= 0.0 && a < 180.0)) {
                printf("POINTS 0.0000000000\n"); return 0;
            }
            double rad = a * PI / 180.0;
            double cu = cos(rad), su = sin(rad);
            double h = 0.5 * (fabs(cu) + fabs(su));
            double viol = 0.0;
            viol = max(viol, h - x);
            viol = max(viol, (x + h) - L);
            viol = max(viol, h - y);
            viol = max(viol, (y + h) - L);
            if (!(viol <= 1e-7)) {
                printf("POINTS 0.0000000000\n"); return 0;
            }
            cx[i] = x; cy[i] = y;
            ux[i] = cu; uy[i] = su;
            vx[i] = -su; vy[i] = cu;
            hh[i] = h;
        }

        unordered_map<Cell, vector<int>, CellHash> grid;
        grid.reserve((size_t)max<long long>(16, min<long long>(n * 2, 2000000)));
        bool valid = true;
        for (long long i = 0; i < n && valid; ++i) {
            double x = cx[i], y = cy[i], h = hh[i];
            long long xlo = cellIndex(x - h), xhi = cellIndex(x + h);
            long long ylo = cellIndex(y - h), yhi = cellIndex(y + h);
            if (xlo > xhi) swap(xlo, xhi);
            if (ylo > yhi) swap(ylo, yhi);
            vector<int> cand;
            for (long long gx = xlo; gx <= xhi; ++gx) {
                for (long long gy = ylo; gy <= yhi; ++gy) {
                    auto found = grid.find(Cell{gx, gy});
                    if (found != grid.end()) {
                        for (int j : found->second) {
                            // SAT on the four edge normals.
                            const double axes[4][2] = {
                                {ux[i], uy[i]}, {vx[i], vy[i]},
                                {ux[j], uy[j]}, {vx[j], vy[j]}
                            };
                            bool separated = false;
                            for (int ax = 0; ax < 4; ++ax) {
                                double nx = axes[ax][0], ny = axes[ax][1];
                                double p1 = cx[i] * nx + cy[i] * ny;
                                double p2 = cx[j] * nx + cy[j] * ny;
                                double r1 = 0.5 * (fabs(ux[i] * nx + uy[i] * ny) +
                                                   fabs(vx[i] * nx + vy[i] * ny));
                                double r2 = 0.5 * (fabs(ux[j] * nx + uy[j] * ny) +
                                                   fabs(vx[j] * nx + vy[j] * ny));
                                double ov = min(p1 + r1, p2 + r2) - max(p1 - r1, p2 - r2);
                                if (ov <= 1e-7) { separated = true; break; }
                            }
                            if (!separated) { valid = false; break; }
                        }
                    }
                    if (!valid) break;
                }
                if (!valid) break;
            }
            if (!valid) break;
            for (long long gx = xlo; gx <= xhi; ++gx)
                for (long long gy = ylo; gy <= yhi; ++gy)
                    grid[Cell{gx, gy}].push_back((int)i);
        }
        if (!valid) {
            printf("POINTS 0.0000000000\n"); return 0;
        }

        // Perfect-square exact target rule.
        long long root = (long long)llround(sqrt((double)n));
        while ((root + 1) * (root + 1) <= n) ++root;
        while (root * root > n) --root;
        bool perfect = (root * root == n);
        double P;
        if (perfect) {
            double target = sqrt((double)n);
            P = (L <= target + 1e-12) ? 100.0 : 0.0;
        } else {
            double s = lookupS(n);
            if (!(L > 0.0) || !(s > 0.0)) {
                P = 0.0;
            } else {
                double low = 60.0 * s / L;
                if (low <= 60.0) P = max(0.0, low);
                else P = min(100.0, 60.0 + log(s / L));
            }
        }
        if (!(P >= 0.0)) P = 0.0;
        if (P > 100.0) P = 100.0;
        printf("POINTS %.10f\n", P);
    } catch (...) {
        printf("POINTS 0.0000000000\n");
    }
    return 0;
}
