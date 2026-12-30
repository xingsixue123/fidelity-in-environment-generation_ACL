// Checker for problem 112 (SphereSpread).
// usage: check <input> <contestant output> <reference file>
// The reference file's first value is the stored reference distance R (> 0).
#include <bits/stdc++.h>
#include "common.h"
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 4) grader_fail("usage: check <input> <output> <ref>");
    FILE* fi = fopen(argv[1], "r");
    if (!fi) grader_fail("cannot open input");
    int n;
    if (fscanf(fi, "%d", &n) != 1 || n < 2 || n > 100000) grader_fail("bad input: n");
    fclose(fi);

    double R = 0;
    {
        Reader rr(argv[3], 1ULL << 28);
        if (!rr.opened()) grader_fail("cannot open reference file");
        std::string t;
        if (!rr.token(t, 200)) grader_fail("reference file is empty: stored reference distance R missing");
        if (!parse_real(t.data(), t.size(), R)) grader_fail("reference distance R is not a real number");
        if (!(R > 0)) grader_fail("reference distance R is not positive");
    }

    Reader r(argv[2]);
    if (!r.opened()) invalid("cannot open contestant output");
    double X = need_real(r, "min_dist");
    std::vector<double> px(n), py(n), pz(n);
    for (int i = 0; i < n; i++) {
        px[i] = need_real(r, "x");
        py[i] = need_real(r, "y");
        pz[i] = need_real(r, "z");
        double s = std::sqrt(px[i] * px[i] + py[i] * py[i] + pz[i] * pz[i]);  // distance to the origin
        if (!(s <= 1.0 + 1e-9)) invalid("point " + std::to_string(i + 1) + " lies outside the unit sphere");
    }
    need_eof(r);

    double best = 1e300;
    for (int i = 0; i < n; i++)
        for (int j = i + 1; j < n; j++) {
            double dx = px[i] - px[j], dy = py[i] - py[j], dz = pz[i] - pz[j];
            double d = dx * dx + dy * dy + dz * dz;
            if (d < best) best = d;
        }
    double D = std::sqrt(best);
    double tol = 1e-6 * std::max(1.0, std::fabs(D));
    char msg[300];
    if (!(std::fabs(X - D) <= tol)) {
        snprintf(msg, sizeof msg, "claimed min_dist %.10g differs from actual %.10g by more than 1e-6", X, D);
        invalid(msg);
    }
    double L = 60.0 * X / R;
    double pts = (L <= 60.0) ? std::max(0.0, L) : log_band(X / R);
    snprintf(msg, sizeof msg, "OK: n=%d claimed=%.10f actual=%.10f R=%.10f", n, X, D, R);
    finish(pts, msg);
}
