// Checker for problem 112 (spread n points in the closed unit ball, maximise the minimum pairwise distance).
// The reference distance R for the test's n is read from the reference file (ref/<case>.ref, a single real);
// if that file is missing or unparsable, a built-in table (same values) is used.
#include "ckio.h"
#include <algorithm>
#include <cstdlib>
#include <vector>

// Stored reference distances (best placements found offline by our own optimiser, see DECISIONS.md).
struct RefEntry { int n; double R; };
static const RefEntry TABLE[] = {
    {123, 0.398807159514},
    {234, 0.313548184659},
    {345, 0.271583560171},
    {456, 0.245277590691},
    {527, 0.233552833794},
    {567, 0.227225520976},
    {678, 0.212480438852},
    {789, 0.201787686516},
    {890, 0.193654734490},
    {990, 0.186357440272},
    {991, 0.186314529416},
    {992, 0.186236878530},
    {993, 0.185965932263},
    {994, 0.185965700887},
    {995, 0.185965596485},
    {996, 0.185876255086},
    {997, 0.185826135630},
    {998, 0.185695613782},
    {999, 0.185651262083},
    {1000, 0.185609676138},
};

static double table_lookup(long long n) {
    for (const auto& e : TABLE)
        if (e.n == n) return e.R;
    // n outside the table (never the case for the provided tests): scale the nearest entry by (n0/n)^(1/3)
    const RefEntry* best = &TABLE[0];
    for (const auto& e : TABLE)
        if (std::llabs(e.n - n) < std::llabs(best->n - n)) best = &e;
    return best->R * std::cbrt((double)best->n / (double)n);
}

int main(int argc, char** argv) {
    if (argc < 3) fail("usage: check in out [ref]");
    Reader in(argv[1]);
    long long n;
    if (!in.read_int(n, 2, 1000000)) fail("bad input file");

    double R = -1;
    if (argc >= 4) {
        Reader rf(argv[3]);
        long double v;
        if (rf.ok() && rf.read_real(v) && v > 0) R = (double)v;
    }
    if (!(R > 0)) R = table_lookup(n);
    if (!(R > 0)) fail("internal: no reference distance for n=%lld", n);

    Reader out(argv[2]);
    if (!out.ok()) fail("cannot open output");
    long double claimed;
    if (!out.read_real(claimed)) fail("first token must be the claimed minimum distance (a finite real)");
    std::vector<long double> X(n), Y(n), Z(n);
    const long double LIM = (1.0L + 1e-9L) * (1.0L + 1e-9L);
    for (long long i = 0; i < n; i++) {
        if (!out.read_real(X[i]) || !out.read_real(Y[i]) || !out.read_real(Z[i]))
            fail("point %lld: expected three finite real coordinates", i + 1);
        long double r2 = X[i] * X[i] + Y[i] * Y[i] + Z[i] * Z[i];
        if (r2 > LIM) fail("point %lld lies outside the unit sphere (|p| = %.12Lf)", i + 1, sqrtl(r2));
    }
    if (!out.at_eof()) fail("extra data after the %lld points", n);
    long double best = 1e30L;
    for (long long i = 0; i < n; i++)
        for (long long j = i + 1; j < n; j++) {
            long double dx = X[i] - X[j], dy = Y[i] - Y[j], dz = Z[i] - Z[j];
            long double d2 = dx * dx + dy * dy + dz * dz;
            if (d2 < best) best = d2;
        }
    long double D = sqrtl(best);
    long double tol = 1e-6L * std::max(1.0L, fabsl(D)) + 1e-15L;
    if (fabsl(claimed - D) > tol)
        fail("claimed min_dist %.12Lf does not match the actual minimum distance %.12Lf", claimed, D);
    double x = (double)claimed;  // X = submitted value (validated against the placement)
    note("OK claimed=%.9f actual=%.9Lf reference=%.9f", x, D, R);
    if (!(x > 0)) finish(0.0);
    double low = 60.0 * x / R;
    finish(log_band(low, x / R));
}
