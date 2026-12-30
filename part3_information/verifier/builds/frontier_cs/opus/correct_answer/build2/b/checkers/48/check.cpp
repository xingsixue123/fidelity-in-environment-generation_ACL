// Checker for problem 48: n congruent spheres in the unit cube, maximise radius.
#include "checker_common.h"
using namespace chk;

static void run(const char* inP, const char* outP, const char* refP) {
    Reader in(inP);
    if (!in.ok()) finish(0, "cannot open input");
    long long n = needInt(in, "n");
    if (n < 2 || n > 1000000) finish(0, "bad input");

    // Reference file: "B R" (baseline radius, comparison radius).
    Reader ref(refP);
    double B = -1, R = -1;
    {
        std::string t1, t2;
        if (ref.ok() && ref.next(t1) == 1 && ref.next(t2) == 1) {
            if (!parseReal(t1, B) || !parseReal(t2, R)) B = R = -1;
        }
    }
    if (!(B > 0) || !(R > 0)) finish(0, "missing reference values");

    Reader out(outP);
    if (!out.ok()) reject("cannot open output");
    std::vector<double> P((size_t)(3 * n));
    for (long long i = 0; i < 3 * n; ++i) {
        std::string t = needTok(out, "coordinate");
        double v;
        if (!parseReal(t, v)) reject("coordinate is not a finite real: '" + t.substr(0, 40) + "'");
        if (v < -1e-12 || v > 1.0 + 1e-12) reject("coordinate outside [0,1]: '" + t.substr(0, 40) + "'");
        P[i] = v;
    }
    needEnd(out);  // exactly n triples, nothing else

    double minBoundary = 1e300;
    for (long long i = 0; i < 3 * n; ++i) minBoundary = std::min(minBoundary, std::min(P[i], 1.0 - P[i]));
    double minD2 = 1e300;
    for (long long i = 0; i < n; ++i) {
        const double xi = P[3 * i], yi = P[3 * i + 1], zi = P[3 * i + 2];
        for (long long j = i + 1; j < n; ++j) {
            double dx = xi - P[3 * j], dy = yi - P[3 * j + 1], dz = zi - P[3 * j + 2];
            double d2 = dx * dx + dy * dy + dz * dz;
            if (d2 < minD2) minD2 = d2;
        }
    }
    double rho = std::min(0.5 * std::sqrt(minD2), minBoundary);

    double Pts, L = 0;
    if (R <= B + 1e-15) {
        Pts = (rho + 1e-18 >= R) ? 60.0 : 0.0;
    } else {
        L = 60.0 * std::max(0.0, (rho - B) / (R - B));
        Pts = (L > 60 && rho > 0) ? std::min(100.0, 60.0 + std::log(rho / R)) : std::max(0.0, std::min(60.0, L));
    }
    char msg[256];
    std::snprintf(msg, sizeof msg, "OK rho=%.17g B=%.17g R=%.17g lowband=%.6f", rho, B, R, L);
    finish(Pts, msg);
}
CHECKER_MAIN(run)
