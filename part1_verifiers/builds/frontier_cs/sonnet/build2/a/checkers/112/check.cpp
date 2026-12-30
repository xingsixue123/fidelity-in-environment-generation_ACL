// Problem 112: SphereSpread.  n points in the unit ball, maximise the minimum pairwise distance.
#include "common.h"
using namespace std;

// Fallback reference used only when no reference file is supplied (rough lattice-density estimate).
static double fallbackRef(int n) {
    if (n == 2) return 2.0;
    return 1.08 * cbrt(5.92 / n);
}

static double run(int argc, char** argv) {
    if (argc < 3) fail("usage");
    Reader in(argv[1]);
    if (!in.ok()) fail("cannot open input");
    int n = (int)in.needLL("n");
    double R = 0;
    if (argc >= 4) {
        Reader rf(argv[3]);
        std::string t;
        if (rf.ok() && rf.token(t, 64)) {
            char* e = nullptr;
            double v = strtod(t.c_str(), &e);
            if (e != t.c_str() && *e == 0 && std::isfinite(v) && v > 0) R = v;
        }
    }
    if (!(R > 0)) R = fallbackRef(n);

    Reader out(argv[2]);
    if (!out.ok()) fail("cannot open output");
    double claimed = out.needDouble("min_dist");
    vector<array<double, 3>> p(n);
    for (int i = 0; i < n; i++)
        for (int k = 0; k < 3; k++) p[i][k] = out.needDouble("coordinate");
    if (!out.atEOF()) fail("trailing garbage after the last point");
    for (int i = 0; i < n; i++) {
        double r2 = p[i][0] * p[i][0] + p[i][1] * p[i][1] + p[i][2] * p[i][2];
        if (!(sqrt(r2) <= 1.0 + 1e-9)) fail("point " + to_string(i + 1) + " lies outside the unit sphere");
    }
    long double best = 1e30L;
    for (int i = 0; i < n; i++)
        for (int j = i + 1; j < n; j++) {
            long double dx = (long double)p[i][0] - p[j][0], dy = (long double)p[i][1] - p[j][1], dz = (long double)p[i][2] - p[j][2];
            long double d2 = dx * dx + dy * dy + dz * dz;
            if (d2 < best) best = d2;
        }
    double actual = (double)sqrtl(best);
    double err = fabs(claimed - actual);
    if (!(err <= 1e-6 || err <= 1e-6 * fabs(actual))) fail("claimed min_dist does not match the placement");
    double X = actual;
    if (!(X > 0)) return 0;
    double L = 60.0 * X / R;
    if (L <= 60.0) return L;
    return min(100.0, 60.0 + log(X / R));  // maximisation: r = X/R
}
int main(int argc, char** argv) { return guardedMain([&] { return run(argc, argv); }); }
