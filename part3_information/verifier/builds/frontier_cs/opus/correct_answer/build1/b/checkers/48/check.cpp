// Checker for problem 48 (n congruent spheres in the unit cube; radius inferred from the centres).
// usage: check <input> <contestant output> <reference file: "B R" (baseline radius, comparison radius)>
#include <bits/stdc++.h>
#include "tok.h"
using namespace std;

int main(int argc, char **argv) {
    if (argc < 3) finish(0, "usage: check in out [ref]");
    long long n;
    {
        TokReader in(argv[1]);
        if (!in.readInt(n, 1, 10000000)) finish(0, "bad input file");
    }
    long long k = 1;
    while (k * k * k < n) k++;
    double B = 1.0 / (2.0 * (double)k), R = B;  // fallback: simple cubic grid baseline only
    if (argc >= 4) {
        TokReader rf(argv[3]);
        double b, r;
        if (rf.ok() && rf.readDouble(b) && rf.readDouble(r)) { B = b; R = r; }
    }
    TokReader out(argv[2]);
    vector<double> X((size_t)n), Y((size_t)n), Z((size_t)n);
    const double TOL = 1e-12;
    double rho = 1e300;
    for (long long i = 0; i < n; i++) {
        double c[3];
        for (int d = 0; d < 3; d++) {
            if (!out.readDouble(c[d])) finish(0, "invalid: expected exactly n lines of three finite reals");
            if (c[d] < -TOL || c[d] > 1.0 + TOL) finish(0, "invalid: coordinate outside [0,1]");
            rho = min(rho, min(c[d], 1.0 - c[d]));
        }
        X[i] = c[0]; Y[i] = c[1]; Z[i] = c[2];
    }
    if (!out.atEOF()) finish(0, "invalid: extra tokens after the n centres");
    double best2 = 1e300;  // minimum squared pairwise distance
    if (n <= 50000) {
        for (long long i = 0; i < n; i++) {
            double xi = X[i], yi = Y[i], zi = Z[i], m = best2;
            for (long long j = i + 1; j < n; j++) {
                double dx = X[j] - xi, dy = Y[j] - yi, dz = Z[j] - zi;
                double d2 = dx * dx + dy * dy + dz * dz;
                if (d2 < m) m = d2;
            }
            best2 = m;
        }
    } else {
        // n spheres of radius r fit only if n*(4/3)pi r^3 <= 1, so 2r <= D; grid of D-sized cells.
        double D = 2.0 * std::cbrt(3.0 / (4.0 * M_PI * (double)n));
        long long G = (long long)std::floor(1.0 / D) + 1;
        unordered_map<long long, vector<int>> cell;
        cell.reserve((size_t)n * 2);
        auto key = [&](long long a, long long b, long long c) { return (a * (G + 2) + b) * (G + 2) + c; };
        auto cid = [&](double v) { long long t = (long long)std::floor((v + TOL) / D); return min(max(t, 0LL), G); };
        for (long long i = 0; i < n; i++) {
            auto &v = cell[key(cid(X[i]), cid(Y[i]), cid(Z[i]))];
            v.push_back((int)i);
            // >64 centres in one cell put two of them within 0.433*D, i.e. radius < 0.22*D, which is
            // below the simple-cubic baseline for such n: the score is 0 whatever the exact radius.
            if (v.size() > 64) finish(0, "valid-looking but heavily clumped: radius below baseline, 0 points");
        }
        for (long long i = 0; i < n; i++) {
            long long a = cid(X[i]), b = cid(Y[i]), c = cid(Z[i]);
            for (long long da = -1; da <= 1; da++) for (long long db = -1; db <= 1; db++) for (long long dc = -1; dc <= 1; dc++) {
                auto it = cell.find(key(a + da, b + db, c + dc));
                if (it == cell.end()) continue;
                for (int j : it->second) if (j > i) {
                    double dx = X[j] - X[i], dy = Y[j] - Y[i], dz = Z[j] - Z[i];
                    best2 = min(best2, dx * dx + dy * dy + dz * dz);
                }
            }
        }
        best2 = min(best2, D * D);  // pairs in non-adjacent cells are farther than D >= 2r
    }
    if (n >= 2) rho = min(rho, 0.5 * std::sqrt(best2));
    double x = rho, P;
    if (R <= B + 1e-15) P = (x + 1e-18 >= R) ? 60.0 : 0.0;
    else {
        double Lx = 60.0 * max(0.0, (x - B) / (R - B));
        P = (Lx <= 60.0) ? Lx : ((x > 0 && R > 0) ? min(100.0, 60.0 + log(x / R)) : 0.0);
    }
    char b[200];
    snprintf(b, sizeof b, "OK radius=%.15f baseline B=%.15f comparison R=%.15f", x, B, R);
    finish(P, b);
}
