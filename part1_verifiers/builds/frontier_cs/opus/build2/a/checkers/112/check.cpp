// Checker for problem 112 (spread n points in the unit ball, maximise the minimum pairwise distance).
// Reference file: a single positive real R = reference minimum distance for this n
// (produced offline by our own optimiser, see DECISIONS.md).
#include "common.h"
#include <algorithm>
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <input> <output> [ref]");
    Reader in(argv[1]);
    long long n;
    if (!in.readInt(n, 2, 1000000)) finish(0, "bad input file");

    double R = 0;
    if (argc >= 4) {
        Reader rf(argv[3]);
        double v;
        if (rf.readDouble(v) && v > 0) R = v;
    }
    if (!(R > 0)) {
        // Fallback only if the reference file is missing: density estimate of a good packing
        // (n spheres of diameter d in a ball of radius 1 + d/2 at packing density 0.64).
        double rho = std::cbrt(0.64 / (double)n);   // (d/2) / (1 + d/2)
        R = 2.0 * rho / (1.0 - rho);
        if (n == 2) R = 2.0;
    }

    Reader out(argv[2]);
    double X;
    if (!out.readDouble(X)) fail("cannot read min_dist");
    std::vector<double> P(3 * n);
    for (long long i = 0; i < n; ++i) {
        for (int c = 0; c < 3; ++c)
            if (!out.readDouble(P[3 * i + c])) fail("cannot read coordinates of point " + std::to_string(i + 1));
        double x = P[3 * i], y = P[3 * i + 1], z = P[3 * i + 2];
        double r = std::sqrt(x * x + y * y + z * z);
        if (!(r <= 1.0 + 1e-9 + 1e-15)) {
            char buf[160];
            std::snprintf(buf, sizeof buf, "point %lld lies outside the unit ball (|p| = %.15g)", i + 1, r);
            fail(buf);
        }
    }
    double best2 = INFINITY;
    for (long long i = 0; i < n; ++i) {
        const double xi = P[3 * i], yi = P[3 * i + 1], zi = P[3 * i + 2];
        for (long long j = i + 1; j < n; ++j) {
            double dx = xi - P[3 * j], dy = yi - P[3 * j + 1], dz = zi - P[3 * j + 2];
            double d2 = dx * dx + dy * dy + dz * dz;
            if (d2 < best2) best2 = d2;
        }
    }
    double D = std::sqrt(best2);
    double tol = 1e-6 * std::max(1.0, std::fabs(D)) + 1e-12;
    if (!(std::fabs(X - D) <= tol)) {
        char buf[160];
        std::snprintf(buf, sizeof buf, "claimed min_dist %.12g differs from the actual %.12g", X, D);
        fail(buf);
    }
    double L = 60.0 * X / R;
    double pts = bandScore(L, X / R);
    char buf[200];
    std::snprintf(buf, sizeof buf, "OK claimed=%.12g actual=%.12g reference=%.12g", X, D, R);
    finish(pts, buf);
}
