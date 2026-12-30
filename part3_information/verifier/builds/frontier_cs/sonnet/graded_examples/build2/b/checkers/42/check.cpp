// Checker for 42: pack n unit squares (arbitrary rotation) in a square container of side L
#include "tok.h"
#include <vector>
#include <algorithm>
#include <unordered_map>

static const double EPS = 1e-7;

struct Sq { double x, y, c, s; };  // center and cos/sin of the angle

// table of recorded comparison side lengths s(m) for m <= 100 (fallback only; the ref file normally gives s(n))
static double table100(int m) {
    switch (m) {
        case 1: return 1; case 2: case 3: case 4: return 2;
        case 5: return 2.7072; case 10: return 3.7071068; case 17: return 4.6756; case 19: return 4.885618083;
        case 26: return 5.62132034; case 28: return 5.82842712; case 29: return 5.9344; case 44: return 7.0;
        case 66: return 8.65685425; case 67: return 8.70710685; case 68: return 8.82287565; case 74: return 9.0;
        case 89: return 9.9497475;
        default: return -1;
    }
}

int main(int argc, char** argv) {
    if (argc < 3) { printf("usage\nPOINTS 0\n"); return 0; }
    long long n;
    {
        FILE* f = fopen(argv[1], "r");
        if (!f || fscanf(f, "%lld", &n) != 1 || n < 1) { printf("bad input\nPOINTS 0\n"); return 0; }
        fclose(f);
    }
    double s = -1;
    if (argc >= 4) {
        FILE* g = fopen(argv[3], "r");
        if (g) {
            double v;
            if (fscanf(g, "%lf", &v) == 1 && v > 0) s = v;
            fclose(g);
        }
    }
    long long r0 = (long long)floor(sqrt((double)n) + 0.5);
    bool isSquare = (r0 * r0 == n);
    if (s <= 0 && !isSquare) {
        // s(n) = 2*s(ceil(n/4)) for n > 100
        int j = 0;
        long long m = n;
        while (m > 100) { m = (m + 3) / 4; j++; }
        double b = table100((int)m);
        if (b < 0) b = ceil(sqrt((double)m));  // unknown record: fall back to the grid side
        s = b * (double)(1LL << j);
    }

    Tok t;
    if (!t.open(argv[2])) fail("cannot open output");
    char b[96];
    double L;
    if (t.next(b, sizeof b) != 1 || !parseD(b, L)) fail("bad L");
    if (!(L > 0)) fail("L must be positive");
    std::vector<Sq> sq(n);
    const double PI = acos(-1.0);
    for (long long i = 0; i < n; i++) {
        double x, y, a;
        if (t.next(b, sizeof b) != 1 || !parseD(b, x)) fail("missing / malformed x");
        if (t.next(b, sizeof b) != 1 || !parseD(b, y)) fail("missing / malformed y");
        if (t.next(b, sizeof b) != 1 || !parseD(b, a)) fail("missing / malformed angle");
        if (!(a >= 0 && a < 180)) fail("angle outside [0,180)");
        double rad = a * PI / 180.0;
        sq[i] = {x, y, cos(rad), sin(rad)};
    }
    if (!t.atEof()) fail("extra tokens after the squares");
    // containment
    for (long long i = 0; i < n; i++) {
        double hx = 0.5 * (fabs(sq[i].c) + fabs(sq[i].s));  // half extent of the rotated unit square (axis-aligned)
        double lo_x = sq[i].x - hx, hi_x = sq[i].x + hx, lo_y = sq[i].y - hx, hi_y = sq[i].y + hx;
        if (lo_x < -EPS || lo_y < -EPS || hi_x > L + EPS || hi_y > L + EPS) fail("square outside the container");
    }
    if (L > 1e6) {  // astronomically large container: valid at best, worth < 1e-4 points
        printf("L=%g too large to matter\n", L);
        emit(isSquare ? 0 : 0);
        return 0;
    }
    // non-overlap via spatial hashing + SAT penetration depth
    const double CELL = 1.5;
    long long W = (long long)(L / CELL) + 4;
    std::vector<std::pair<long long, int>> cells(n);
    for (long long i = 0; i < n; i++) {
        long long cx = (long long)floor((sq[i].x + EPS) / CELL) + 1, cy = (long long)floor((sq[i].y + EPS) / CELL) + 1;
        cells[i] = {cx * (W + 8) + cy, (int)i};
    }
    std::sort(cells.begin(), cells.end());
    auto overlaps = [&](const Sq& P, const Sq& Q) -> bool {
        double dx = Q.x - P.x, dy = Q.y - P.y;
        if (dx * dx + dy * dy >= 2.0 + 1e-6) return false;  // centers farther than the diagonal
        const double* ax[4];
        double axes[4][2] = {{P.c, P.s}, {-P.s, P.c}, {Q.c, Q.s}, {-Q.s, Q.c}};
        (void)ax;
        for (int k = 0; k < 4; k++) {
            double wx = axes[k][0], wy = axes[k][1];
            double hP = 0.5 * (fabs(wx * P.c + wy * P.s) + fabs(-wx * P.s + wy * P.c));
            double hQ = 0.5 * (fabs(wx * Q.c + wy * Q.s) + fabs(-wx * Q.s + wy * Q.c));
            double d = fabs(wx * dx + wy * dy);
            double ov = hP + hQ - d;
            if (ov <= EPS) return false;  // separated (or penetration within tolerance)
        }
        return true;
    };
    for (long long idx = 0; idx < n; idx++) {
        int i = cells[idx].second;
        long long key = cells[idx].first;
        long long cx = key / (W + 8), cy = key % (W + 8);
        for (int ox = -1; ox <= 1; ox++)
            for (int oy = -1; oy <= 1; oy++) {
                long long k2 = (cx + ox) * (W + 8) + (cy + oy);
                auto it = std::lower_bound(cells.begin(), cells.end(), std::make_pair(k2, -1));
                for (; it != cells.end() && it->first == k2; ++it) {
                    int j = it->second;
                    if (j <= i) continue;
                    if (overlaps(sq[i], sq[j])) fail("two squares overlap");
                }
            }
    }
    double P;
    if (isSquare) P = (L <= sqrt((double)n) + 1e-12) ? 100.0 : 0.0;
    else {
        double Lx = 60.0 * s / L;
        P = (Lx <= 60.0) ? Lx : std::min(100.0, 60.0 + log(s / L));
    }
    printf("n=%lld L=%.9f s=%.9f\n", n, L, s);
    emit(P);
    return 0;
}
