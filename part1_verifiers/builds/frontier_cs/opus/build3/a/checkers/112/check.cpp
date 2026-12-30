// Checker for problem 112 (SphereSpread).
// usage: check <input> <contestant output> <reference file with R>
//
// Reference file: first token = R, the stored reference minimum distance
// (computed offline by our own optimizer, see DECISIONS.md).
#include "common.h"
#include <algorithm>

// Fallback reference if the .ref file is missing/unreadable: a golden-spiral
// placement on the unit sphere (simple, deterministic baseline).
static double fallbackR(int n) {
    std::vector<double> x(n), y(n), z(n);
    const double ga = M_PI * (3.0 - std::sqrt(5.0));
    for (int i = 0; i < n; i++) {
        double zz = 1.0 - 2.0 * (i + 0.5) / n;
        double r = std::sqrt(std::max(0.0, 1.0 - zz * zz));
        x[i] = r * std::cos(ga * i); y[i] = r * std::sin(ga * i); z[i] = zz;
    }
    double best = 1e18;
    for (int i = 0; i < n; i++)
        for (int j = i + 1; j < n; j++) {
            double dx = x[i] - x[j], dy = y[i] - y[j], dz = z[i] - z[j];
            best = std::min(best, dx * dx + dy * dy + dz * dz);
        }
    return std::sqrt(best);
}

int main(int argc, char** argv) {
    if (argc < 3) reject("usage");
    Reader in(argv[1]);
    int n;
    if (!in.readInt(n, 2, 100000)) reject("bad input");

    double R = -1;
    if (argc >= 4) {
        Reader rf(argv[3]);
        double v;
        if (rf.readDouble(v) && v > 0) R = v;
    }
    if (!(R > 0)) R = fallbackR(n);

    Reader out(argv[2]);
    double X;
    if (!out.readDouble(X)) reject("cannot read min_dist");
    std::vector<double> px(n), py(n), pz(n);
    for (int i = 0; i < n; i++) {
        if (!out.readDouble(px[i]) || !out.readDouble(py[i]) || !out.readDouble(pz[i]))
            reject("cannot read point coordinates");
        double r = std::sqrt(px[i] * px[i] + py[i] * py[i] + pz[i] * pz[i]);
        if (!(r <= 1.0 + 1e-9)) reject("point outside the unit sphere");
    }
    double best = 1e300;
    for (int i = 0; i < n; i++)
        for (int j = i + 1; j < n; j++) {
            double dx = px[i] - px[j], dy = py[i] - py[j], dz = pz[i] - pz[j];
            double d2 = dx * dx + dy * dy + dz * dz;
            if (d2 < best) best = d2;
        }
    double D = std::sqrt(best);
    double err = std::fabs(X - D);
    if (!(err <= 1e-6 || err <= 1e-6 * std::fabs(D))) reject("claimed min_dist does not match the placement");

    double L = 60.0 * X / R;
    double pts;
    if (L <= 60.0) pts = std::max(0.0, L);
    else pts = std::min(100.0, 60.0 + std::log(X / R));
    char msg[160];
    snprintf(msg, sizeof msg, "ok, n=%d claimed=%.9f actual=%.9f R=%.9f", n, X, D, R);
    finish(pts, msg);
}
