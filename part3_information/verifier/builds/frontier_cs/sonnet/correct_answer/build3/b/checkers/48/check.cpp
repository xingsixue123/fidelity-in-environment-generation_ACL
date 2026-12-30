// Problem 48: n equal spheres in the unit cube; score from the inferred common radius
//   r(C) = min( 0.5 * min_{i!=j} |ci-cj| , min_i dist(ci, cube boundary) ).
// Reference file: "R B" = comparison radius and baseline radius (B = simple cubic arrangement, 1/(2*ceil(cbrt n))).
#include "common.h"

static double min_pair_distance(const vector<array<double,3>>& P) {
    size_t n = P.size();
    double best = 1e300;
    if (n <= 20000) {
        for (size_t i = 0; i < n; i++)
            for (size_t j = i + 1; j < n; j++) {
                double dx = P[i][0] - P[j][0], dy = P[i][1] - P[j][1], dz = P[i][2] - P[j][2];
                double d2 = dx * dx + dy * dy + dz * dz;
                if (d2 < best) best = d2;
            }
        return sqrt(best);
    }
    // grid with doubling cell size until the minimum found is certified
    double c = 1.0 / ceil(cbrt((double)n));
    while (true) {
        int K = (int)ceil(1.0 / c);
        vector<vector<int>> cells((size_t)K * K * K);
        auto idx = [&](double v) { int t = (int)floor(v / c); return min(max(t, 0), K - 1); };
        for (size_t i = 0; i < n; i++)
            cells[((size_t)idx(P[i][0]) * K + idx(P[i][1])) * K + idx(P[i][2])].push_back((int)i);
        best = 1e300;
        for (int a = 0; a < K; a++) for (int b = 0; b < K; b++) for (int d = 0; d < K; d++) {
            auto& cu = cells[((size_t)a * K + b) * K + d];
            for (int da = -1; da <= 1; da++) for (int db = -1; db <= 1; db++) for (int dd = -1; dd <= 1; dd++) {
                int a2 = a + da, b2 = b + db, d2_ = d + dd;
                if (a2 < 0 || b2 < 0 || d2_ < 0 || a2 >= K || b2 >= K || d2_ >= K) continue;
                auto& cv = cells[((size_t)a2 * K + b2) * K + d2_];
                for (int i : cu) for (int j : cv) if (i < j) {
                    double dx = P[i][0] - P[j][0], dy = P[i][1] - P[j][1], dz = P[i][2] - P[j][2];
                    double q = dx * dx + dy * dy + dz * dz;
                    if (q < best) best = q;
                }
            }
        }
        if (best < 1e300 && sqrt(best) <= c) return sqrt(best);
        if (c >= 2.0) return best < 1e300 ? sqrt(best) : 1e300;
        c *= 2;
    }
}

static void run(int argc, char** argv) {
    Reader in; must_load(in, argv[1]);
    ll n; in.nextInt(n);
    if (n < 2 || n > 3000000) { printf("bad n\n"); emit_points(0); return; }
    Reader out; load_output(out, argv[2]);
    vector<array<double,3>> P(n);
    const double TOL = 1e-12;
    double bd = 1e300;
    for (ll i = 0; i < n; i++)
        for (int k = 0; k < 3; k++) {
            double v;
            if (!out.nextDouble(v)) fail("missing or non-finite coordinate");
            if (v < -TOL || v > 1 + TOL) fail("coordinate outside [0,1]");
            P[i][k] = v;
            bd = min(bd, min(v, 1.0 - v));
        }
    if (!out.atEnd()) fail("extra tokens after n triples");
    double dmin = min_pair_distance(P);
    double rho = min(0.5 * dmin, bd);
    // reference
    double R = 0, Bl = 0;
    bool haveRef = false;
    if (argc > 3) {
        string s = read_small_file(argv[3]);
        if (sscanf(s.c_str(), "%lf %lf", &R, &Bl) == 2 && R > 0) haveRef = true;
    }
    int k = (int)llround(cbrt((double)n));
    while ((ll)k * k * k < n) k++;
    while (k > 1 && (ll)(k - 1) * (k - 1) * (k - 1) >= n) k--;
    if (!haveRef) { Bl = 1.0 / (2.0 * k); R = Bl; }
    double P_;
    const double EQTOL = 1e-12;   // statement says 1e-18, which is below double resolution at these magnitudes
    if (R <= Bl + 1e-15) P_ = (rho + EQTOL >= R) ? 60.0 : 0.0;
    else {
        double L = 60.0 * max(0.0, (rho - Bl) / (R - Bl));
        if (rho <= 0) P_ = 0;
        else P_ = (L <= 60.0) ? L : min(100.0, 60.0 + log(rho / R));
    }
    printf("n=%lld rho=%.15g R=%.15g B=%.15g\n", n, rho, R, Bl);
    emit_points(P_);
}
CHECKER_MAIN(run)
