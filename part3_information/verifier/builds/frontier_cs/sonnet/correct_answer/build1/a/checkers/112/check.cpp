// Problem 112 (SphereSpread): n points in the unit ball, maximise the minimum pairwise distance.
// Reference distance R (60-point level) is read from the reference file (checkers/112/ref/<case>.ref).
#include "ckcommon.h"
using namespace std;
typedef long double ld;

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    Reader in;
    if (!in.open(argv[1])) finish(0, "cannot open input");
    long long n;
    if (!in.readInt(n) || n < 2 || n > 20000) finish(0, "bad input");
    // reference
    double R = 0;
    if (argc >= 4) {
        Reader rf;
        if (rf.open(argv[3], 1 << 16)) { double v; if (rf.readDouble(v) && v > 0) R = v; }
    }
    if (!(R > 0)) {
        // safety net only (the environment ships a reference for every test): packing-density estimate
        double t = cbrt(0.58 / (double)n);
        R = 2.0 * t / (1.0 - t);
        if (n <= 12) R = 1.0;
    }
    Reader out;
    if (!out.open(argv[2], 32ULL << 20)) finish(0, "cannot open output");
    double claimed;
    if (!out.readDouble(claimed)) finish(0, "missing / malformed min_dist");
    vector<array<ld,3>> p(n);
    for (long long i = 0; i < n; i++) {
        for (int k = 0; k < 3; k++) {
            double v;
            if (!out.readDouble(v)) finish(0, "missing / malformed coordinate");
            p[i][k] = v;
        }
        ld s = p[i][0] * p[i][0] + p[i][1] * p[i][1] + p[i][2] * p[i][2];
        if (!(s <= 1.0L + 1e-9L)) finish(0, "point outside the unit sphere");
    }
    ld best = 1e30L;
    for (long long i = 0; i < n; i++) for (long long j = i + 1; j < n; j++) {
        ld dx = p[i][0] - p[j][0], dy = p[i][1] - p[j][1], dz = p[i][2] - p[j][2];
        ld d2 = dx * dx + dy * dy + dz * dz;
        if (d2 < best) best = d2;
    }
    double X = (double)sqrtl(best);
    if (!(fabs(claimed - X) <= 1e-6 * max(1.0, fabs(X)))) {
        char b[160]; snprintf(b, sizeof b, "claimed min_dist %.9f differs from actual %.9f", claimed, X);
        finish(0, b);
    }
    double L = 60.0 * X / R;
    double P = logBand(L, X / R);
    char b[160]; snprintf(b, sizeof b, "ok: min_dist=%.9f ref=%.9f", X, R);
    finish(P, b);
}
