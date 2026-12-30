// Problem 48 - sphere packing in the unit cube.
// ref file: "B R" (baseline and comparison radii, decimal strings rounded to 12 places).
#include "common.h"
#include "table.h"

int main(int argc, char** argv) {
    if (argc < 3) { printf("usage\n"); print_points(0); return 0; }
    vector<ll> in;
    if (!readInputInts(argv[1], in) || in.empty()) finishMsg(0, "bad input file");
    ll n = in[0];
    if (n < 1 || n > 20000000) finishMsg(0, "unsupported n");

    double B = -1, R = -1;
    for (auto& c : refCandidates(argv[1], argc > 3 ? argv[3] : nullptr, TABLE, sizeof(TABLE) / sizeof(TABLE[0]))) {
        double b, r;
        if (c.size() >= 2 && parseDoubleStrict(c[0], b) && parseDoubleStrict(c[1], r) && b > 0 && r > 0) { B = b; R = r; break; }
    }
    if (B < 0) finishMsg(0, "no usable reference value");

    TokenReader tr(argv[2]);
    if (!tr.ok()) INVALID("cannot open output");
    vector<array<double, 3>> P;
    P.reserve((size_t)min<ll>(n, 1 << 20));
    double wall = INFINITY;   // distance of a centre to the nearest face (may be slightly negative within tolerance)
    const double TOL = 1e-12;
    for (ll i = 0; i < n; i++) {
        array<double, 3> p;
        for (int d = 0; d < 3; d++) {
            double v;
            int s = readReal(tr, v);
            if (s != RD_OK) INVALID("sphere %lld coordinate %d: %s", i + 1, d, rname(s));
            if (v < -TOL || v > 1.0 + TOL) INVALID("sphere %lld coordinate %d outside [0,1]", i + 1, d);
            p[d] = v;
            wall = min(wall, min(v, 1.0 - v));
        }
        P.push_back(p);
    }
    if (!tr.onlyWsLeft()) INVALID("extra content after the n centres");

    // minimum pairwise distance by sweeping over x
    vector<int> ord(n);
    iota(ord.begin(), ord.end(), 0);
    sort(ord.begin(), ord.end(), [&](int a, int b) { return P[a][0] < P[b][0]; });
    double best2 = INFINITY;
    for (ll ii = 0; ii < n; ii++) {
        const auto& a = P[ord[ii]];
        for (ll jj = ii + 1; jj < n; jj++) {
            const auto& b = P[ord[jj]];
            double dx = b[0] - a[0];
            if (dx * dx >= best2) break;
            double dy = b[1] - a[1], dz = b[2] - a[2];
            double d2 = dx * dx + dy * dy + dz * dz;
            if (d2 < best2) best2 = d2;
        }
    }
    double rho = wall;
    if (n >= 2) rho = min(rho, 0.5 * sqrt(best2));

    double pts;
    if (R <= B + 1e-15) {
        pts = (rho + 1e-18 >= R) ? 60.0 : 0.0;
    } else {
        long double L = 60.0L * max<long double>(0.0L, ((long double)rho - B) / ((long double)R - B));
        if (!(rho > 0)) pts = 0;
        else if (L <= 60.0L) pts = (double)L;
        else pts = (double)min<long double>(100.0L, 60.0L + logl((long double)rho / R));
    }
    finishMsg(pts, "valid: rho=%.12f B=%.12f R=%.12f", rho, B, R);
}
