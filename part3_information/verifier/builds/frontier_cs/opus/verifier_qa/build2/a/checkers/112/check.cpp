// Checker for problem 112 (SphereSpread). Usage: check <input> <output> <ref>
// R (the 60-point reference distance) is the first value of the ref file; a missing or
// non-positive R is a grader failure (no POINTS line, exit code 2), not a contestant zero.
#include "tokreader.h"
#include <vector>
#include <algorithm>

static void fail(const char* why) { printf("INVALID: %s\n", why); emitPoints(0); exit(0); }

int main(int argc, char** argv) {
    if (argc < 4) { fprintf(stderr, "GRADER FAILURE: usage check <in> <out> <ref>\n"); printf("GRADER FAILURE\n"); return 2; }
    TokReader in(argv[1]);
    long long n;
    if (!in.ok || !in.readInt(n) || n < 2) { fprintf(stderr, "GRADER FAILURE: bad input file\n"); printf("GRADER FAILURE\n"); return 2; }
    TokReader rf(argv[3]);
    double R = 0;
    if (!rf.ok || !rf.readReal(R) || !(R > 0)) {
        fprintf(stderr, "GRADER FAILURE: missing or non-positive reference distance in %s\n", argv[3]);
        printf("GRADER FAILURE: missing or non-positive reference distance\n");
        return 2;
    }
    TokReader out(argv[2]);
    if (!out.ok) fail("cannot open output");
    double X;
    if (!out.readReal(X)) fail("cannot read min_dist");
    std::vector<long double> px(n), py(n), pz(n);
    for (long long i = 0; i < n; i++) {
        double x, y, z;
        if (!out.readReal(x) || !out.readReal(y) || !out.readReal(z)) fail("cannot read point coordinates");
        long double nr = sqrtl((long double)x * x + (long double)y * y + (long double)z * z);
        if (nr > 1.0L + 1e-9L) fail("point outside the unit sphere (tolerance 1e-9)");
        px[i] = x; py[i] = y; pz[i] = z;
    }
    if (!out.atEndOnlyWs()) fail("extra output after answer");
    long double best2 = 1e30L;
    for (long long i = 0; i < n; i++)
        for (long long j = 0; j < i; j++) {
            long double dx = px[i] - px[j], dy = py[i] - py[j], dz = pz[i] - pz[j];
            long double d2 = dx * dx + dy * dy + dz * dz;
            if (d2 < best2) best2 = d2;
        }
    long double D = sqrtl(best2);
    long double diff = fabsl((long double)X - D);
    if (diff > 1e-6L && diff > 1e-6L * fabsl(D)) {
        printf("claimed min_dist %.12f but actual %.12Lf\n", X, D);
        fail("claimed min_dist does not match actual minimum distance (tolerance 1e-6)");
    }
    double L = 60.0 * X / R, P;
    if (L <= 60) P = std::max(0.0, L);
    else P = std::min(100.0, 60.0 + std::log(X / R));
    printf("n=%lld claimed=%.9f actual=%.9Lf R=%.9f points=%.6f\n", n, X, D, R, P);
    emitPoints(P);
    return 0;
}
