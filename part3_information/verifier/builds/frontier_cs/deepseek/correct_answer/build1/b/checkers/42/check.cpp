#include <bits/stdc++.h>
using namespace std;

struct Scanner {
    FILE* f = nullptr;
    static const int BUF = 1 << 16;
    vector<char> buf;
    int idx = 0, sz = 0;
    Scanner(const char* path) { f = fopen(path, "rb"); buf.resize(BUF); }
    ~Scanner() { if (f) fclose(f); }
    int getChar() {
        if (!f) return -1;
        if (idx >= sz) { sz = (int)fread(buf.data(), 1, BUF, f); idx = 0; if (sz <= 0) return -1; }
        return (unsigned char)buf[idx++];
    }
    bool nextToken(string& s, int maxlen = 256) {
        s.clear(); int c;
        do { c = getChar(); if (c < 0) return false; } while (isspace(c));
        bool over = false;
        while (c >= 0 && !isspace(c)) { if ((int)s.size() < maxlen) s.push_back((char)c); else over = true; c = getChar(); }
        if (over) s.push_back('!');
        return true;
    }
    bool nextLong(long long& v) {
        string s; if (!nextToken(s, 80)) return false;
        errno = 0; char* e = nullptr; v = strtoll(s.c_str(), &e, 10);
        return !errno && e == s.c_str() + s.size() && !s.empty();
    }
    bool nextDouble(double& v) {
        string s; if (!nextToken(s, 512)) return false;
        errno = 0; char* e = nullptr; v = strtod(s.c_str(), &e);
        return !errno && e == s.c_str() + s.size() && !s.empty() && isfinite(v);
    }
    bool hasExtra() { string s; return nextToken(s, 256); }
};

static const int SMALL_N = 100;
static const long double SMALL[101] = {
    0.0000000000L,
    1.0000000000L,
    2.0000000000L,
    2.0000000000L,
    2.0000000000L,
    2.9995020000L,
    3.0000000000L,
    3.0000000000L,
    3.0000000000L,
    3.0000000000L,
    4.0000000000L,
    4.0000000000L,
    4.0000000000L,
    4.0000000000L,
    4.0000000000L,
    4.0000000000L,
    4.0000000000L,
    5.0000000000L,
    5.0000000000L,
    5.0000000000L,
    5.0000000000L,
    5.0000000000L,
    5.0000000000L,
    5.0000000000L,
    5.0000000000L,
    5.0000000000L,
    6.0000000000L,
    6.0000000000L,
    6.0000000000L,
    6.0000000000L,
    6.0000000000L,
    6.0000000000L,
    6.0000000000L,
    6.0000000000L,
    6.0000000000L,
    6.0000000000L,
    6.0000000000L,
    7.0000000000L,
    7.0000000000L,
    7.0000000000L,
    7.0000000000L,
    7.0000000000L,
    7.0000000000L,
    7.0000000000L,
    7.0000000000L,
    7.0000000000L,
    7.0000000000L,
    7.0000000000L,
    7.0000000000L,
    7.0000000000L,
    8.0000000000L,
    8.0000000000L,
    8.0000000000L,
    8.0000000000L,
    8.0000000000L,
    8.0000000000L,
    8.0000000000L,
    8.0000000000L,
    8.0000000000L,
    8.0000000000L,
    8.0000000000L,
    8.0000000000L,
    8.0000000000L,
    8.0000000000L,
    8.0000000000L,
    9.0000000000L,
    9.0000000000L,
    9.0000000000L,
    9.0000000000L,
    9.0000000000L,
    9.0000000000L,
    9.0000000000L,
    9.0000000000L,
    9.0000000000L,
    9.0000000000L,
    9.0000000000L,
    9.0000000000L,
    9.0000000000L,
    9.0000000000L,
    9.0000000000L,
    9.0000000000L,
    9.0000000000L,
    10.0000000000L,
    10.0000000000L,
    10.0000000000L,
    10.0000000000L,
    10.0000000000L,
    10.0000000000L,
    10.0000000000L,
    10.0000000000L,
    10.0000000000L,
    10.0000000000L,
    10.0000000000L,
    10.0000000000L,
    10.0000000000L,
    10.0000000000L,
    10.0000000000L,
    10.0000000000L,
    10.0000000000L,
    10.0000000000L,
    10.0000000000L
};

long double sfun(long long n) {
    if (n <= SMALL_N) return SMALL[(int)n];
    long long k = (n + 3) / 4;
    return 2.0L * sfun(k);
}

struct Key { long long x, y; };
struct KeyHash {
    size_t operator()(Key const& k) const noexcept {
        uint64_t a = (uint64_t)k.x, b = (uint64_t)k.y;
        uint64_t h = a * 0x9e3779b97f4a7c15ULL ^ (b + 0x9e3779b97f4a7c15ULL + (a << 6) + (a >> 2));
        h ^= h >> 29; h *= 0xbf58476d1ce4e5b9ULL; h ^= h >> 32;
        return (size_t)h;
    }
};
struct KeyEq {
    bool operator()(Key const& a, Key const& b) const noexcept { return a.x == b.x && a.y == b.y; }
};

int main(int argc, char** argv) {
    if (argc < 3) { printf("POINTS 0\n"); return 0; }
    Scanner in(argv[1]);
    long long n64;
    if (!in.nextLong(n64) || n64 < 1 || n64 > 100000) { printf("POINTS 0\n"); return 0; }
    int n = (int)n64;
    Scanner out(argv[2]);
    double L;
    if (!out.nextDouble(L) || L <= 0.0) { printf("POINTS 0\n"); return 0; }
    if (L > 1e15) { printf("POINTS 0\n"); return 0; }

    vector<double> X(n), Y(n), C(n), S(n), H(n);
    bool ok = true;
    for (int i = 0; i < n; i++) {
        double x, y, a;
        if (!out.nextDouble(x) || !out.nextDouble(y) || !out.nextDouble(a)) { ok = false; break; }
        if (a < -1e-7 || a > 180.0 + 1e-7) { ok = false; break; }
        if (a >= 180.0) a = 0.0;
        if (a < 0.0) a = 0.0;
        double rad = a * (double)3.14159265358979323846264338327950288L / 180.0;
        double c = cos(rad), s = sin(rad);
        double h = 0.5 * (fabs(c) + fabs(s));
        const double eps = 1e-7;
        if (x - h < -eps || x + h > L + eps || y - h < -eps || y + h > L + eps) { ok = false; break; }
        X[i] = x; Y[i] = y; C[i] = c; S[i] = s; H[i] = h;
    }
    if (ok && out.hasExtra()) ok = false;
    if (!ok) { printf("POINTS 0\n"); return 0; }

    const double eps = 1e-7;
    auto separated = [&](int i, int j) -> bool {
        double dx = X[j] - X[i], dy = Y[j] - Y[i];
        for (int k = 0; k < 4; k++) {
            double ax, ay;
            if (k == 0) { ax = C[i]; ay = S[i]; }
            else if (k == 1) { ax = -S[i]; ay = C[i]; }
            else if (k == 2) { ax = C[j]; ay = S[j]; }
            else { ax = -S[j]; ay = C[j]; }
            double dist = fabs(dx * ax + dy * ay);
            double ra = 0.5 * (fabs(C[i] * ax + S[i] * ay) + fabs(-S[i] * ax + C[i] * ay));
            double rb = 0.5 * (fabs(C[j] * ax + S[j] * ay) + fabs(-S[j] * ax + C[j] * ay));
            if (ra + rb - dist <= eps) return true;
        }
        return false;
    };

    unordered_map<Key, int, KeyHash, KeyEq> grid;
    grid.reserve((size_t)n * 2 + 16);
    for (int i = 0; i < n && ok; i++) {
        long long cx = (long long)floor(2.0 * X[i]);
        long long cy = (long long)floor(2.0 * Y[i]);
        for (long long dx = -3; dx <= 3 && ok; dx++) {
            for (long long dy = -3; dy <= 3 && ok; dy++) {
                auto it = grid.find(Key{cx + dx, cy + dy});
                if (it != grid.end()) {
                    if (!separated(i, it->second)) ok = false;
                }
            }
        }
        if (!ok) break;
        Key key{cx, cy};
        if (grid.find(key) != grid.end()) { ok = false; break; }
        grid.emplace(key, i);
    }
    if (!ok) { printf("POINTS 0\n"); return 0; }

    long long r = (long long)llround(sqrt((long double)n));
    bool isSquare = (r * r == (long long)n);
    double P;
    if (isSquare) {
        long double target = sqrt((long double)n);
        P = ((long double)L <= target + 1e-12L) ? 100.0 : 0.0;
    } else {
        long double s = sfun(n);
        long double Lscore = 60.0L * s / (long double)L;
        if (Lscore <= 60.0L) {
            P = (double)Lscore;
        } else {
            long double rr = s / (long double)L;
            P = (double)min((long double)100.0L, 60.0L + logl(rr));
        }
    }
    if (P > 100.0) P = 100.0;
    if (P < 0.0) P = 0.0;
    printf("POINTS %.10f\n", P);
    return 0;
}
