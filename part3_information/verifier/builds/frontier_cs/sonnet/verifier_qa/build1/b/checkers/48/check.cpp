// Problem 48: n congruent spheres in the unit cube; score by inferred common radius rho.
#include "common.h"
using namespace std;

static long long cubeRootCeil(long long n) {
    long long c = 1;
    while (c * c * c < n) c++;
    return c;
}
static double round12(long double v) {
    long long k = llroundl(v * 1e12L);
    return (double)k / 1e12;
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    FileTokens in;
    long long n;
    if (!in.load(argv[1]) || !in.ll(n) || n < 2 || n > 1000000) finish(0, "bad input file");
    // stored baseline B and comparison R (both rounded to 12 decimals)
    double B = round12(1.0L / (2.0L * (long double)cubeRootCeil(n)));
    double R = round12(powl(4.0L * sqrtl(2.0L) * (long double)n, -1.0L / 3.0L));
    if (argc >= 4) {
        FileTokens ref;
        double b, r;
        if (ref.load(argv[3]) && ref.dbl(b) && ref.dbl(r) && b > 0 && r > 0) { B = b; R = r; }
    }

    Out out(argv[2]);
    if (!out.f) invalid("cannot open output");
    vector<double> P((size_t)n * 3);
    const double TOL = 1e-12;
    double bd = 1e300;                 // min distance to the cube boundary
    for (long long i = 0; i < n; i++) {
        for (int d = 0; d < 3; d++) {
            double v;
            if (!out.nextReal(v)) invalid("missing/malformed coordinate");
            if (v < -TOL || v > 1.0 + TOL) invalid("coordinate outside [0,1]");
            P[(size_t)i * 3 + d] = v;
            bd = min(bd, min(v, 1.0 - v));
        }
    }
    if (!out.onlyWhitespaceLeft()) invalid("trailing content after n triples");
    double minD2 = 1e300;
#ifndef THRESH
#define THRESH 40000
#endif
    if (n <= THRESH) {
        for (long long i = 0; i < n; i++) {
            const double* a = &P[(size_t)i * 3];
            for (long long j = i + 1; j < n; j++) {
                const double* b = &P[(size_t)j * 3];
                double dx = a[0] - b[0], dy = a[1] - b[1], dz = a[2] - b[2];
                double d2 = dx * dx + dy * dy + dz * dz;
                if (d2 < minD2) minD2 = d2;
            }
        }
    } else {
        // uniform grid nearest-pair search for large n (not used by the official tests)
        long long g = max(1LL, (long long)cbrt((double)n));
        auto cid = [&](double v) { long long c = (long long)(v * g); return min(g - 1, max(0LL, c)); };
        vector<vector<int>> cells((size_t)(g * g * g));
        for (long long i = 0; i < n; i++)
            cells[(size_t)((cid(P[(size_t)i * 3]) * g + cid(P[(size_t)i * 3 + 1])) * g + cid(P[(size_t)i * 3 + 2]))].push_back((int)i);
        // min distance can be larger than one cell only if every pair is far apart; fall back to ring growth
        for (long long ring = 1;; ring++) {
            double cur = minD2;
            for (long long x = 0; x < g; x++)
                for (long long y = 0; y < g; y++)
                    for (long long z = 0; z < g; z++) {
                        auto& c = cells[(size_t)((x * g + y) * g + z)];
                        if (c.empty()) continue;
                        for (long long X = max(0LL, x - ring); X <= min(g - 1, x + ring); X++)
                            for (long long Y = max(0LL, y - ring); Y <= min(g - 1, y + ring); Y++)
                                for (long long Z = max(0LL, z - ring); Z <= min(g - 1, z + ring); Z++) {
                                    auto& e = cells[(size_t)((X * g + Y) * g + Z)];
                                    for (int i : c)
                                        for (int j : e) {
                                            if (j <= i) continue;
                                            double dx = P[(size_t)i * 3] - P[(size_t)j * 3], dy = P[(size_t)i * 3 + 1] - P[(size_t)j * 3 + 1], dz = P[(size_t)i * 3 + 2] - P[(size_t)j * 3 + 2];
                                            minD2 = min(minD2, dx * dx + dy * dy + dz * dz);
                                        }
                                }
                    }
            (void)cur;
            double covered = (double)ring / (double)g;       // all pairs closer than this have been examined
            if (minD2 <= covered * covered || ring >= g) break;
        }
    }
    double rho = min(0.5 * sqrt(minD2), bd);
    if (!(rho > 0)) rho = 0;
    double Pts;
    if (R <= B + 1e-15) {
        Pts = (rho + 1e-18 >= R) ? 60.0 : 0.0;
    } else {
        double Lx = 60.0 * max(0.0, (rho - B) / (R - B));
        if (Lx <= 60.0) Pts = Lx;
        else Pts = min(100.0, 60.0 + log(rho / R));
    }
    char msg[240];
    snprintf(msg, sizeof msg, "valid rho=%.12f B=%.12f R=%.12f", rho, B, R);
    finish(Pts, msg);
}
