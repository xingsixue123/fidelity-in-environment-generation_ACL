// Checker for problem 48: n equal spheres in the unit cube, maximise the common radius.
#include "tok.h"
#include <vector>
#include <algorithm>
#include <array>

int main(int argc, char **argv) {
    if (argc < 3) zero("usage: check <in> <out> [ref]");
    Reader in(argv[1]);
    long long n;
    if (!in.readInt(n) || n < 1 || n > 2000000) zero("bad input");
    // Baseline B = simple cubic lattice radius 1/(2*ceil(cbrt n)); comparison R = (4*sqrt(2)*n)^(-1/3)
    // (radius at which n spheres reach FCC density pi/(3 sqrt 2) in the unit cube). Both were
    // identified from the owner's graded points; the .ref file may override them ("B R").
    long long k = 1; while (k * k * k < n) k++;
    double B = 1.0 / (2.0 * (double)k);
    double R = std::cbrt(1.0 / (4.0 * std::sqrt(2.0) * (double)n));
    if (argc >= 4) {
        Reader rf(argv[3]); double b, r;
        if (rf.readDouble(b) && rf.readDouble(r) && b > 0 && r > 0) { B = b; R = r; }
    }
    Reader out(argv[2]);
    std::vector<std::array<double, 3>> c(n);
    const double TOL = 1e-12;
    double bnd = 1e300;
    for (long long i = 0; i < n; i++) {
        for (int d = 0; d < 3; d++) {
            double v;
            if (!out.readDouble(v)) zero("cannot read coordinate (expected exactly n triples of finite reals)");
            if (v < -TOL || v > 1.0 + TOL) zero("coordinate outside [0,1]");
            c[i][d] = v;
            bnd = std::min(bnd, std::min(v, 1.0 - v));
        }
    }
    if (!out.atEof()) zero("extra data after n triples");
    // minimum pairwise distance: sweep over points sorted by x
    std::vector<int> idx(n);
    for (long long i = 0; i < n; i++) idx[i] = (int)i;
    std::sort(idx.begin(), idx.end(), [&](int a, int b) { return c[a][0] < c[b][0]; });
    double best = 1e300;  // squared distance
    for (long long a = 0; a < n; a++) {
        const auto &p = c[idx[a]];
        for (long long b = a + 1; b < n; b++) {
            const auto &q = c[idx[b]];
            double dx = q[0] - p[0];
            if (dx * dx >= best) break;
            double dy = q[1] - p[1], dz = q[2] - p[2];
            double d2 = dx * dx + dy * dy + dz * dz;
            if (d2 < best) best = d2;
        }
    }
    double rho = bnd;
    if (n >= 2) rho = std::min(rho, 0.5 * std::sqrt(best));
    double P;
    if (R <= B + 1e-15) P = (rho + 1e-18 >= R) ? 60.0 : 0.0;
    else {
        double L = 60.0 * std::max(0.0, (rho - B) / (R - B));
        if (L <= 60) P = L;
        else P = std::min(100.0, 60.0 + std::log(rho / R));
    }
    char b[200]; std::snprintf(b, sizeof b, "valid: rho=%.15g baseline B=%.15g reference R=%.15g", rho, B, R);
    finish(P, b);
}
