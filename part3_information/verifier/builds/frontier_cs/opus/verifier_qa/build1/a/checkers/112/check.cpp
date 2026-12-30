// Checker for problem 112 (spread n points in the unit ball).
// Output: claimed min_dist X, then n points (3 reals each); nothing else. Valid iff every point has
// |p| <= 1 + 1e-9 and X matches the recomputed minimum pairwise distance D within absolute or
// relative error 1e-6. Score uses X against R = first value of the stored reference output
// (ref file); a missing / non-positive R is a grader failure (no POINTS line, exit code 3).
#include "checklib.h"
#include <algorithm>
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 4) grader_fail("usage: check <input> <output> <ref>");
    check_output_size(argv[2]);
    FILE* fin = fopen(argv[1], "r");
    if (!fin) grader_fail("cannot open input");
    int n;
    if (fscanf(fin, "%d", &n) != 1 || n < 2 || n > 100000) grader_fail("bad input");
    fclose(fin);

    double R;
    {
        TokenReader rr(argv[3]);
        std::string tok;
        if (!rr.ok() || !rr.next(tok, 400) || !parse_real(tok, R) || !(R > 0))
            grader_fail("reference file missing or without a positive reference distance");
    }

    TokenReader tr(argv[2]);
    if (!tr.ok()) invalid("cannot open output");
    std::string tok;
    double X;
    if (!tr.next(tok, 400) || tr.lastTooLong() || !parse_real(tok, X)) invalid("first token must be the real min_dist");
    std::vector<double> x(n), y(n), z(n);
    for (int i = 0; i < n; ++i) {
        double* c[3] = {&x[i], &y[i], &z[i]};
        for (int k = 0; k < 3; ++k)
            if (!tr.next(tok, 400) || tr.lastTooLong() || !parse_real(tok, *c[k]))
                invalid("point " + std::to_string(i + 1) + ": expected 3 real coordinates");
        double r = std::sqrt(x[i] * x[i] + y[i] * y[i] + z[i] * z[i]);
        if (!(r <= 1.0 + 1e-9)) invalid("point " + std::to_string(i + 1) + " lies outside the unit sphere");
    }
    if (!tr.onlyWhitespaceLeft()) invalid("extra output after the n points");

    double best = 1e300;
    for (int i = 0; i < n; ++i)
        for (int j = i + 1; j < n; ++j) {
            double dx = x[i] - x[j], dy = y[i] - y[j], dz = z[i] - z[j];
            double d = dx * dx + dy * dy + dz * dz;
            if (d < best) best = d;
        }
    double D = std::sqrt(best);
    double err = std::fabs(X - D);
    if (!(err <= 1e-6 || err <= 1e-6 * std::fabs(D)))
        invalid("claimed min_dist does not match the actual minimum distance");

    double Lx = 60.0 * X / R;
    char msg[160];
    snprintf(msg, sizeof msg, "OK claimed=%.9f actual=%.9f R=%.9f", X, D, R);
    finish(score_max(X, R, Lx), msg);
}
