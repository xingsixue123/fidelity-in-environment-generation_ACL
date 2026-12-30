// Checker for problem 112 (spread n points in the unit ball, maximize the minimum pairwise distance).
#include <bits/stdc++.h>
#include "common.h"
using namespace std;
typedef long double LD;

// Fallback reference distances (same values as ref/<case>.ref), used only if the reference file is
// missing or unreadable. Filled from our own optimizer runs.
static const pair<int, double> FALLBACK[] = {
#include "fallback_table.inc"
};

static double fallback_reference(long long n) {
    for (auto& p : FALLBACK) if (p.first == n) return p.second;
    // Unknown n: density-based estimate of a good packing (packing density 0.6 of spheres of radius
    // d/2 inside a ball of radius 1+d/2).
    double k = cbrt(0.6 / (double)n);
    return min(2.0, 2.0 * k / (1.0 - k));
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <in> <out> [ref]");
    Reader in, out;
    if (!in.open(argv[1])) finish(0, "cannot open input");
    if (!out.open(argv[2])) reject("cannot open output");
    string t;
    long long n;
    if (!in.token(t) || !parse_ll(t, n) || n < 2 || n > 100000) finish(0, "bad input n");

    double R = -1;
    if (argc >= 4) {
        Reader rf;
        if (rf.open(argv[3]) && rf.token(t)) { double v; if (parse_double(t, v) && v > 0) R = v; }
    }
    if (!(R > 0)) R = fallback_reference(n);

    auto readreal = [&](const char* what) -> LD {
        string s;
        if (!out.token(s, 80)) reject(string("unexpected end of output while reading ") + what);
        double v;
        if (!parse_double(s, v)) reject(string("malformed real number for ") + what + ": '" + s.substr(0, 40) + "'");
        // re-parse in long double for extra precision
        return strtold(s.c_str(), nullptr);
    };
    LD X = readreal("min_dist");
    vector<LD> x(n), y(n), z(n);
    for (long long i = 0; i < n; i++) {
        x[i] = readreal("coordinate"); y[i] = readreal("coordinate"); z[i] = readreal("coordinate");
        LD r = sqrtl(x[i] * x[i] + y[i] * y[i] + z[i] * z[i]);
        if (r > 1.0L + 1e-9L) reject("point " + to_string(i + 1) + " lies outside the unit sphere");
    }
    LD best = INFINITY;
    for (long long i = 0; i < n; i++)
        for (long long j = i + 1; j < n; j++) {
            LD dx = x[i] - x[j], dy = y[i] - y[j], dz = z[i] - z[j];
            LD d2 = dx * dx + dy * dy + dz * dz;
            if (d2 < best) best = d2;
        }
    LD Dact = sqrtl(best);
    LD err = fabsl(X - Dact);
    if (!(err <= 1e-6L || err <= 1e-6L * fabsl(Dact)))
        reject("claimed min_dist does not match the actual minimum pairwise distance");

    double Xd = (double)X;
    double P;
    if (Xd <= 0) P = 0;
    else P = band_points(60.0 * Xd / R, Xd / R);
    char buf[200];
    snprintf(buf, sizeof buf, "OK claimed=%.9f actual=%.9Lf reference=%.9f", Xd, Dact, R);
    finish(P, buf);
}
