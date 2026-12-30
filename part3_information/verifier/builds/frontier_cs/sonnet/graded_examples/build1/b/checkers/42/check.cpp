// Checker for problem 42: pack n unit squares (rotations allowed) into a square container, minimise L.
// usage: check <input> <output> <reference>
// reference file: one real number s(n) = stored comparison side length (non-square n).
#include <bits/stdc++.h>
using namespace std;

static void finish(double p) {
    if (!(p >= 0)) p = 0;
    if (p > 100) p = 100;
    printf("POINTS %.9f\n", p);
    exit(0);
}
static void fail(const char* why) {
    printf("invalid: %s\n", why);
    finish(0);
}
static bool readFile(const char* path, string& s, size_t cap) {
    FILE* f = fopen(path, "rb");
    if (!f) return false;
    static char buf[1 << 16];
    size_t r;
    while ((r = fread(buf, 1, sizeof buf, f)) > 0) {
        if (s.size() + r > cap) { s.append(buf, cap - s.size()); fclose(f); return true; }
        s.append(buf, r);
    }
    fclose(f);
    return true;
}

static const double EPS = 1e-7;
struct Sq { double x, y, c, s; };  // center, cos, sin of the rotation

int main(int argc, char** argv) {
    if (argc < 3) fail("usage");
    string in;
    readFile(argv[1], in, 1 << 20);
    long long n;
    {
        istringstream is(in);
        if (!(is >> n) || n < 1) { printf("bad input\n"); finish(0); }
    }
    double sref = 0;
    if (argc >= 4) {
        string rs;
        readFile(argv[3], rs, 1 << 16);
        sref = atof(rs.c_str());
    }
    string out;
    if (!readFile(argv[2], out, 1u << 26)) fail("cannot open output");
    vector<double> v;
    v.reserve(3 * n + 2);
    {
        size_t i = 0, SZ = out.size();
        while (i < SZ) {
            while (i < SZ && isspace((unsigned char)out[i])) i++;
            if (i >= SZ) break;
            size_t j = i;
            while (j < SZ && !isspace((unsigned char)out[j])) j++;
            if (j - i > 60) fail("token too long");
            for (size_t k = i; k < j; k++) {
                char ch = out[k];
                if (!(isdigit((unsigned char)ch) || ch == '+' || ch == '-' || ch == '.' || ch == 'e' || ch == 'E'))
                    fail("non-numeric token");
            }
            string t = out.substr(i, j - i);
            char* endp = nullptr;
            double d = strtod(t.c_str(), &endp);
            if (endp != t.c_str() + t.size()) fail("malformed number");
            if (!std::isfinite(d)) fail("non-finite number");
            v.push_back(d);
            i = j;
            if ((long long)v.size() > 3 * n + 1) fail("too many numbers");
        }
    }
    if ((long long)v.size() != 3 * n + 1) fail("expected L and 3n numbers");
    double L = v[0];
    if (!(L > 0)) fail("L must be positive");
    if (L > 1e9) fail("L absurdly large");
    vector<Sq> q(n);
    const double PI = acos(-1.0);
    for (long long i = 0; i < n; i++) {
        double x = v[1 + 3 * i], y = v[2 + 3 * i], a = v[3 + 3 * i];
        if (!(a >= 0 && a < 180)) fail("angle out of [0,180)");
        double r = a * PI / 180.0;
        q[i] = {x, y, cos(r), sin(r)};
    }
    // containment: all four corners within [0,L]^2 (violation <= EPS)
    for (long long i = 0; i < n; i++) {
        double hx = 0.5 * (fabs(q[i].c) + fabs(q[i].s));  // half-extent of the rotated unit square
        if (q[i].x - hx < -EPS || q[i].x + hx > L + EPS || q[i].y - hx < -EPS || q[i].y + hx > L + EPS)
            fail("square outside the container");
    }
    // non-overlap via SAT, broad phase on a uniform grid
    const double CELL = 1.5;
    unordered_map<long long, vector<int>> grid;
    grid.reserve(n * 2 + 1);
    auto key = [&](long long cx, long long cy) { return cx * 2000003LL + cy; };
    vector<array<long long, 2>> cell(n);
    for (long long i = 0; i < n; i++) {
        long long cx = (long long)floor(q[i].x / CELL), cy = (long long)floor(q[i].y / CELL);
        cell[i] = {cx, cy};
        grid[key(cx, cy)].push_back((int)i);
    }
    auto overlapDepth = [&](const Sq& a, const Sq& b) -> double {
        // returns penetration depth (<=0 means separated/touching)
        double dx = b.x - a.x, dy = b.y - a.y;
        double best = 1e18;
        // axes: a's two axes, b's two axes
        const double ax[4][2] = {{a.c, a.s}, {-a.s, a.c}, {b.c, b.s}, {-b.s, b.c}};
        for (int k = 0; k < 4; k++) {
            double ux = ax[k][0], uy = ax[k][1];
            // projection radius of a and b on axis u
            double ra = 0.5 * (fabs(a.c * ux + a.s * uy) + fabs(-a.s * ux + a.c * uy));
            double rb = 0.5 * (fabs(b.c * ux + b.s * uy) + fabs(-b.s * ux + b.c * uy));
            double dist = fabs(dx * ux + dy * uy);
            double ov = ra + rb - dist;  // >0 overlap along the axis
            if (ov < best) best = ov;
            if (best <= 0) return best;
        }
        return best;
    };
    for (long long i = 0; i < n; i++) {
        for (long long ddx = -1; ddx <= 1; ddx++)
            for (long long ddy = -1; ddy <= 1; ddy++) {
                auto it = grid.find(key(cell[i][0] + ddx, cell[i][1] + ddy));
                if (it == grid.end()) continue;
                for (int j : it->second) {
                    if (j <= i) continue;
                    double dx = q[j].x - q[i].x, dy = q[j].y - q[i].y;
                    if (dx * dx + dy * dy > 2.0 + 1e-3) continue;
                    double depth = overlapDepth(q[i], q[j]);
                    if (depth > EPS) fail("two squares overlap");
                }
            }
    }
    long long r = (long long)llround(sqrt((double)n));
    bool isSq = (r * r == n);
    double P;
    if (isSq) {
        P = (L <= (double)r + 1e-12) ? 100.0 : 0.0;
    } else {
        if (!(sref > 0)) fail("missing reference");
        double Lx = 60.0 * sref / L;
        if (Lx <= 60.0) P = Lx;
        else P = min(100.0, 60.0 + log(sref / L));
    }
    printf("valid L=%.9f s=%.9f\n", L, sref);
    finish(P);
}
