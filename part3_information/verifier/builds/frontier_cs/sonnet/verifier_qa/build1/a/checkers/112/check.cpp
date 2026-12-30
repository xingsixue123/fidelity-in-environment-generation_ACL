// Problem 112 (SphereSpread): n points in the unit ball, maximise the minimum pairwise distance.
// usage: check <input> <contestant output> <reference>
// reference file: first token = stored reference minimum distance R (>0) for this test case.
#include "tok.h"

int main(int argc, char** argv) {
    install_guard();
    if (argc < 4) grader_failure("usage: check input output reference");
    FILE* fin = fopen(argv[1], "r");
    if (!fin) grader_failure("cannot open input");
    int n;
    if (fscanf(fin, "%d", &n) != 1 || n < 2) grader_failure("bad input");
    fclose(fin);

    // ---- reference R: first value of the stored reference output (grader failure if absent) ----
    double Rref = 0;
    {
        Reader rr(argv[3]);
        if (!rr.opened()) grader_failure("reference file missing");
        string t;
        bool tl;
        if (!rr.token(t, tl, 64) || tl || !parse_real(t, Rref)) grader_failure("reference file has no numeric first value");
        if (!(Rref > 0) || !std::isfinite(Rref)) grader_failure("reference value is not positive");
    }

    Reader rd(argv[2]);
    if (!rd.opened()) fail("cannot open output");
    string t;
    bool tl;
    double claimed;
    if (!rd.token(t, tl, 64)) fail("empty output");
    if (tl || !parse_real(t, claimed)) fail("min_dist is not a valid real number");
    vector<array<long double, 3>> P(n);
    for (int i = 0; i < n; i++) {
        for (int k = 0; k < 3; k++) {
            double v;
            if (!rd.token(t, tl, 64)) fail("fewer than n points");
            if (tl || !parse_real(t, v)) fail("malformed coordinate");
            P[i][k] = v;
        }
        long double r2 = P[i][0] * P[i][0] + P[i][1] * P[i][1] + P[i][2] * P[i][2];
        if (!(r2 <= 1.0L + 1e-9L)) fail("point " + to_string(i + 1) + " lies outside the unit sphere");
    }
    if (!rd.only_ws_left()) fail("extra output after the answer");

    long double best = 1e30L;
    for (int i = 0; i < n; i++)
        for (int j = i + 1; j < n; j++) {
            long double dx = P[i][0] - P[j][0], dy = P[i][1] - P[j][1], dz = P[i][2] - P[j][2];
            long double d2 = dx * dx + dy * dy + dz * dz;
            if (d2 < best) best = d2;
        }
    double actual = (double)sqrtl(best);
    double diff = fabs(actual - claimed);
    if (!(diff <= 1e-6 || diff <= 1e-6 * fabs(actual)))
        fail("claimed min_dist " + to_string(claimed) + " does not match actual " + to_string(actual));
    double X = claimed;  // owner ruling: X is the claimed value (validated against the actual one)
    double Pts;
    if (X <= 0) Pts = 0;
    else {
        double L = 60.0 * X / Rref;
        if (L <= 60.0) Pts = L;
        else Pts = min(100.0, 60.0 + log(X / Rref));
    }
    char buf[200];
    snprintf(buf, sizeof buf, "ok: n=%d claimed=%.9f actual=%.9f R=%.9f", n, claimed, actual, Rref);
    finish(Pts, buf);
}
