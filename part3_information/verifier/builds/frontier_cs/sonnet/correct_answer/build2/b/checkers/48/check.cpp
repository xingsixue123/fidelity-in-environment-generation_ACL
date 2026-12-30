// Problem 48: n congruent spheres in the unit cube; radius inferred from the centres.
// Reference file: "B R" = baseline radius and comparison radius stored with the test.
#include "common.h"
int main(int argc, char** argv) {
    if (argc < 3) { emit_points(0); return 0; }
    FILE* fi = fopen(argv[1], "rb");
    if (!fi) reject("cannot open input");
    ll n;
    if (fscanf(fi, "%lld", &n) != 1 || n < 1 || n > 20000) reject("bad input");
    fclose(fi);
    double B = -1, R = -1;
    if (argc >= 4) {
        auto v = read_all_tokens(argv[3]);
        if (v.size() >= 2) { parse_double(v[0].c_str(), B); parse_double(v[1].c_str(), R); }
    }
    if (!(R > 0)) {   // fallback: simple-cubic baseline, and no better comparison
        ll D = 1; while (D * D * D < n) D++;
        B = 1.0 / (2.0 * D); R = B;
    }
    FILE* fo = fopen(argv[2], "rb");
    if (!fo) reject("cannot open output");
    Tok tk(fo);
    std::vector<double> P(3 * n);
    for (ll i = 0; i < 3 * n; i++) {
        double v;
        if (!tk.next() || tk.tooLong || !parse_double(tk.tok, v)) reject("expected exactly n triples of finite reals");
        if (v < -1e-12 || v > 1.0 + 1e-12) reject("coordinate outside [0,1]");
        P[i] = v;
    }
    if (!tk.atEOF()) reject("extra tokens after n triples");
    double wall = 1e18;
    for (ll i = 0; i < n; i++)
        for (int c = 0; c < 3; c++) {
            double v = P[3 * i + c];
            wall = std::min(wall, std::min(v, 1.0 - v));
        }
    // minimum pairwise distance: sort along x, sweep with pruning
    std::vector<int> ord(n);
    for (ll i = 0; i < n; i++) ord[i] = (int)i;
    std::sort(ord.begin(), ord.end(), [&](int a, int b) { return P[3 * a] < P[3 * b]; });
    double best2 = 1e18;
    for (ll a = 0; a < n; a++) {
        int i = ord[a];
        for (ll b = a + 1; b < n; b++) {
            int j = ord[b];
            double dx = P[3 * j] - P[3 * i];
            if (dx * dx >= best2) break;
            double dy = P[3 * j + 1] - P[3 * i + 1], dz = P[3 * j + 2] - P[3 * i + 2];
            double d2 = dx * dx + dy * dy + dz * dz;
            if (d2 < best2) best2 = d2;
        }
    }
    double rho = wall;
    if (n >= 2) rho = std::min(rho, 0.5 * sqrt(best2));
    printf("n=%lld rho=%.17g B=%.17g R=%.17g\n", n, rho, B, R);
    if (!(rho > 0)) finish(0.0);
    double P_;
    if (R <= B + 1e-15) {
        P_ = (rho + 1e-18 >= R) ? 60.0 : 0.0;
    } else {
        double L = 60.0 * std::max(0.0, (rho - B) / (R - B));
        if (L <= 60.0) P_ = L;
        else P_ = std::min(100.0, 60.0 + log(rho / R));
    }
    finish(P_);
}
