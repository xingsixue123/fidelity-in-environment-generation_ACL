// Checker for problem 48: n congruent spheres in the unit cube.
// rho = min( 1/2 * min_{i<j} |c_i - c_j| , min_i dist(c_i, cube boundary) ).
// Output must be exactly n triples of finite reals, nothing else; every
// coordinate must lie in [-1e-12, 1 + 1e-12].
// Reference file: "B <baseline radius>\nR <comparison radius>"; fallback when
// missing: B = 1/(2*ceil(cbrt(n))) and R from the embedded table (by n).
#include "common.h"
#include <algorithm>
using namespace chk;

struct FB { long long n; double R; };
#include "fallback.h"  // static const FB FALLBACK[]

static double baselineB(long long n) {
    long long k = 1;
    while (k * k * k < n) k++;
    return 1.0 / (2.0 * (double)k);
}

int main(int argc, char** argv) {
    if (argc < 3) zero("usage: check <in> <out> [ref]");
    long long n;
    {
        Reader in(argv[1]);
        if (!in.readInt(n, 1, 1000000)) zero("bad input");
    }
    double B = -1, R = -1;
    if (argc >= 4) {
        Reader rf(argv[3]);
        std::string key;
        double v;
        while (rf.opened() && rf.token(key) && rf.readReal(v)) {
            if (key == "B") B = v;
            else if (key == "R") R = v;
        }
    }
    if (B < 0) B = baselineB(n);
    if (R < 0)
        for (const auto& e : FALLBACK)
            if (e.n == n) R = e.R;
    if (R < 0) R = B;  // unknown n: only the baseline is known

    Reader out(argv[2]);
    if (!out.opened()) zero("cannot open output");
    std::vector<double> X(n), Y(n), Z(n);
    char msg[200];
    const double TOL = 1e-12;
    double bd = 1e300;
    for (long long i = 0; i < n; i++) {
        double c[3];
        for (int k = 0; k < 3; k++) {
            if (!out.readReal(c[k])) {
                snprintf(msg, sizeof msg, "centre %lld: missing or invalid coordinate", i + 1);
                zero(msg);
            }
            if (c[k] < -TOL || c[k] > 1.0 + TOL) {
                snprintf(msg, sizeof msg, "centre %lld: coordinate %.17g outside [0,1]", i + 1, c[k]);
                zero(msg);
            }
            bd = std::min(bd, std::min(c[k], 1.0 - c[k]));
        }
        X[i] = c[0];
        Y[i] = c[1];
        Z[i] = c[2];
    }
    if (out.hasToken()) zero("extra text after the n triples");

    // minimum pairwise squared distance
    double best2 = 1e300;
    if (n <= 30000) {
        for (long long i = 0; i < n; i++) {
            double xi = X[i], yi = Y[i], zi = Z[i];
            for (long long j = i + 1; j < n; j++) {
                double dx = xi - X[j], dy = yi - Y[j], dz = zi - Z[j];
                double d2 = dx * dx + dy * dy + dz * dz;
                if (d2 < best2) best2 = d2;
            }
        }
    } else {  // x-sorted sweep with pruning (only for n beyond the official range)
        std::vector<long long> o(n);
        for (long long i = 0; i < n; i++) o[i] = i;
        std::sort(o.begin(), o.end(), [&](long long a, long long b) { return X[a] < X[b]; });
        for (long long a = 0; a < n; a++)
            for (long long b = a + 1; b < n; b++) {
                double dx = X[o[b]] - X[o[a]];
                if (dx * dx >= best2) break;
                double dy = Y[o[a]] - Y[o[b]], dz = Z[o[a]] - Z[o[b]];
                double d2 = dx * dx + dy * dy + dz * dz;
                if (d2 < best2) best2 = d2;
            }
    }
    double rho = std::min(0.5 * std::sqrt(best2), bd);
    if (n == 1) rho = bd;
    double P;
    if (R <= B + 1e-15) {
        P = (rho + 1e-18 >= R) ? 60.0 : 0.0;
    } else {
        double L = 60.0 * std::max(0.0, (rho - B) / (R - B));
        if (L <= 60.0) P = L;
        else P = std::min(100.0, 60.0 + std::log(rho / R));
    }
    snprintf(msg, sizeof msg, "OK rho=%.17g B=%.17g R=%.17g", rho, B, R);
    finish(P, msg);
}
