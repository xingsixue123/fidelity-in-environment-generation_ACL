// Checker for problem 112 (SphereSpread).
// Reference file: one real number R = stored reference minimum distance (60-point level).
#include "chk.h"
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check in out ref");
    Reader in(argv[1]), out(argv[2]);
    long long n;
    if (!in.readInt(n, 2, 100000)) finish(0, "bad input");
    long double R = 0;
    if (argc >= 4) { Reader rf(argv[3]); if (!rf.readReal(R)) R = 0; }
    if (!(R > 0)) finish(0, "internal error: missing reference distance");

    long double X;
    if (!out.readReal(X)) fail("claimed min_dist missing or not a finite real");
    std::vector<long double> px(n), py(n), pz(n);
    for (long long i = 0; i < n; i++) {
        if (!out.readReal(px[i]) || !out.readReal(py[i]) || !out.readReal(pz[i]))
            fail("coordinates of point " + std::to_string(i + 1) + " missing or invalid");
        long double r = sqrtl(px[i] * px[i] + py[i] * py[i] + pz[i] * pz[i]);
        if (r > 1.0L + 1e-9L) fail("point " + std::to_string(i + 1) + " lies outside the unit sphere");
    }
    if (!out.atEof()) fail("extra data after the points");
    long double best = 1e30L;
    for (long long i = 0; i < n; i++)
        for (long long j = i + 1; j < n; j++) {
            long double dx = px[i] - px[j], dy = py[i] - py[j], dz = pz[i] - pz[j];
            long double d = dx * dx + dy * dy + dz * dz;
            if (d < best) best = d;
        }
    long double D = sqrtl(best);
    long double err = fabsl(X - D);
    if (!(err <= 1e-6L || err <= 1e-6L * fabsl(D)))
        fail("claimed min_dist does not match the actual minimum distance");
    double x = (double)X, a = (double)R;
    double L = 60.0 * x / a;
    double p = scoreMax(x, a, L);
    char buf[200];
    snprintf(buf, sizeof buf, "OK claimed=%.12Lf actual=%.12Lf reference=%.12Lf", X, D, R);
    finish(p, buf);
}
