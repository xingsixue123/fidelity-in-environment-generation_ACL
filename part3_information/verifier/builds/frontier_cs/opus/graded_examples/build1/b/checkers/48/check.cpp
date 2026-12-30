// Checker for problem 48 (equal spheres in the unit cube).
// Usage: check <input> <contestant output> <reference file>
// Reference file: two reals "B R" (baseline radius, comparison radius).  If it is
// missing they are recomputed: B = 1/(2*ceil(cbrt n)) (simple cubic grid) and
// R = (4*sqrt(2)*n)^(-1/3) (FCC-density radius); these reproduce the owner's points.
#include <cmath>
#include <vector>

#include "chk.h"
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <in> <out> [ref]");
    Reader in(argv[1]);
    long long n = needInt(in, 1, 10000000, "n (input)");

    double B = -1, R = -1;
    if (argc >= 4) {
        Reader rf(argv[3]);
        std::string t1, t2;
        double b, r;
        if (rf.ok() && rf.next(t1) && rf.next(t2) && parseReal(t1, b) && parseReal(t2, r)) {
            B = b;
            R = r;
        }
    }
    if (R <= 0) {
        long long k = 1;
        while (k * k * k < n) ++k;
        B = 1.0 / (2.0 * static_cast<double>(k));
        R = std::cbrt(1.0 / (4.0 * std::sqrt(2.0) * static_cast<double>(n)));
    }

    Reader out(argv[2]);
    if (!out.ok()) reject("cannot open output");
    if (n > 200000) reject("n too large for the O(n^2) checker");
    std::vector<double> p(static_cast<size_t>(3 * n));
    const double tol = 1e-12;
    for (long long i = 0; i < 3 * n; ++i) {
        double v = needReal(out, "coordinate");
        if (v < -tol || v > 1.0 + tol) {
            char b[128];
            std::snprintf(b, sizeof b, "coordinate %.17g of center %lld outside [0,1]", v, i / 3 + 1);
            reject(b);
        }
        p[i] = v;
    }
    needEof(out);

    double bnd = 1e300;
    for (long long i = 0; i < 3 * n; ++i) bnd = std::fmin(bnd, std::fmin(p[i], 1.0 - p[i]));
    double best = 1e300;  // min squared distance
    for (long long i = 0; i < n; ++i) {
        const double xi = p[3 * i], yi = p[3 * i + 1], zi = p[3 * i + 2];
        for (long long j = i + 1; j < n; ++j) {
            double dx = xi - p[3 * j], dy = yi - p[3 * j + 1], dz = zi - p[3 * j + 2];
            double d = dx * dx + dy * dy + dz * dz;
            if (d < best) best = d;
        }
    }
    double rho = bnd;
    if (n >= 2) rho = std::fmin(rho, 0.5 * std::sqrt(best));

    char msg[160];
    std::snprintf(msg, sizeof msg, "valid: rho=%.15g, B=%.15g, R=%.15g", rho, B, R);
    if (R <= B + 1e-15) finish(rho + 1e-18 >= R ? 60.0 : 0.0, msg);
    double L = 60.0 * std::fmax(0.0, (rho - B) / (R - B));
    finish(rho > 0 ? bandScore(L, rho / R) : 0.0, msg);
}
