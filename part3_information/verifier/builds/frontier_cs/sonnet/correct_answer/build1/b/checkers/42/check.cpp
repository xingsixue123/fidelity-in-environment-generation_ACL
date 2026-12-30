// Checker for problem 42: pack n unit squares (arbitrary rotation) into an axis-parallel square of side L (minimise L).
#include "tok.h"
#include <vector>
#include <algorithm>
#include <unordered_map>
using namespace std;

static void finish(double p) {
    if (!(p >= 0)) p = 0;
    if (p > 100) p = 100;
    printf("POINTS %.12f\n", p);
    exit(0);
}
static void bad(const char* why) {
    printf("invalid: %s\n", why);
    finish(0);
}

static const double EPS = 1e-7;
struct Sq { double x, y, ux, uy; };  // center, unit direction (cos, sin)

// signed separation: max over the 4 edge-normal axes of (gap along axis); >= -EPS means interiors are disjoint (within tolerance)
static bool disjoint(const Sq& A, const Sq& B) {
    double dx = B.x - A.x, dy = B.y - A.y;
    double axes[4][2] = {{A.ux, A.uy}, {-A.uy, A.ux}, {B.ux, B.uy}, {-B.uy, B.ux}};
    for (int t = 0; t < 4; t++) {
        double ax = axes[t][0], ay = axes[t][1];
        double d = fabs(dx * ax + dy * ay);
        double rA = 0.5 * (fabs(A.ux * ax + A.uy * ay) + fabs(-A.uy * ax + A.ux * ay));
        double rB = 0.5 * (fabs(B.ux * ax + B.uy * ay) + fabs(-B.uy * ax + B.ux * ay));
        double gap = d - rA - rB;
        if (gap >= -EPS) return true;
    }
    return false;
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0);
    FILE* fi = fopen(argv[1], "r");
    if (!fi) { printf("cannot open input\n"); finish(0); }
    long long n;
    if (fscanf(fi, "%lld", &n) != 1 || n < 1) { printf("bad input\n"); finish(0); }
    fclose(fi);
    // reference side length s(n) from the ref file (fallback ceil(sqrt(n)))
    double sref = 0;
    if (argc >= 4) {
        FILE* fr = fopen(argv[3], "r");
        if (fr) { double v; if (fscanf(fr, "%lf", &v) == 1 && v > 0 && std::isfinite(v)) sref = v; fclose(fr); }
    }
    long long rt = (long long)floor(sqrt((double)n));
    while (rt * rt < n) rt++;
    while (rt > 0 && (rt - 1) * (rt - 1) >= n) rt--;
    bool isSquare = (rt * rt == n);
    if (sref <= 0) sref = (double)rt;

    FILE* fo = fopen(argv[2], "rb");
    if (!fo) bad("cannot open output");
    Tok tk(fo);
    string s;
    double L;
    if (!tk.next(s) || !parse_double(s, L)) bad("L missing / not a finite real");
    if (!(L > 0)) bad("L must be positive");
    if (L > 1e12) bad("L absurdly large");
    vector<Sq> sq(n);
    const double R2 = 0.70710678118654752440;  // sqrt(2)/2
    const double PI = 3.14159265358979323846;
    for (long long i = 0; i < n; i++) {
        double x, y, a;
        if (!tk.next(s) || !parse_double(s, x)) bad("missing / bad x");
        if (!tk.next(s) || !parse_double(s, y)) bad("missing / bad y");
        if (!tk.next(s) || !parse_double(s, a)) bad("missing / bad angle");
        if (!(a >= 0.0 && a < 180.0)) bad("angle outside [0,180)");
        double th = a * PI / 180.0;
        sq[i] = {x, y, cos(th), sin(th)};
        // containment: all four corners within [0,L] up to EPS (violation = max outward overshoot)
        double hx = 0.5 * (fabs(sq[i].ux) + fabs(sq[i].uy));  // half-extent of the rotated square along x and y (same for y)
        double hy = 0.5 * (fabs(sq[i].uy) + fabs(sq[i].ux));
        double viol = max(max(-(x - hx), (x + hx) - L), max(-(y - hy), (y + hy) - L));
        if (!(viol <= EPS)) bad("square sticks out of the container");
    }
    (void)R2;
    if (tk.has_more()) bad("extra tokens after the n squares");

    // overlap test with a uniform grid (cell 1.5 > sqrt(2)+eps); squares inserted one by one, early exit on first overlap.
    const double CS = 1.5;
    unordered_map<long long, int> head;
    head.reserve(n * 2 + 16);
    vector<int> nxt(n, -1);
    auto key = [](long long cx, long long cy) { return cx * 4000000007LL + cy; };
    for (long long i = 0; i < n; i++) {
        long long cx = (long long)floor(sq[i].x / CS), cy = (long long)floor(sq[i].y / CS);
        for (long long ax = cx - 1; ax <= cx + 1; ax++)
            for (long long ay = cy - 1; ay <= cy + 1; ay++) {
                auto it = head.find(key(ax, ay));
                if (it == head.end()) continue;
                int cnt = 0;
                for (int j = it->second; j != -1; j = nxt[j]) {
                    double dx = sq[j].x - sq[i].x, dy = sq[j].y - sq[i].y;
                    if (dx * dx + dy * dy < 2.0 * (1.0 + 1e-6) + 1e-9) {  // centers closer than ~sqrt(2): possible overlap
                        if (!disjoint(sq[i], sq[j])) {
                            printf("overlap between squares %d and %lld\n", j + 1, i + 1);
                            bad("squares overlap");
                        }
                    }
                    if (++cnt > 100000000) break;
                }
            }
        auto it = head.find(key(cx, cy));
        if (it == head.end()) { head[key(cx, cy)] = (int)i; }
        else { nxt[i] = it->second; it->second = (int)i; }
    }

    double P;
    if (isSquare) {
        P = (L <= sqrt((double)n) + 1e-12) ? 100.0 : 0.0;
    } else {
        double Lx = 60.0 * sref / L;
        if (Lx <= 60.0) P = Lx;
        else P = min(100.0, 60.0 + log(sref / L));
    }
    printf("L=%.12f ref=%.12f square=%d\n", L, sref, (int)isSquare);
    finish(P);
}
