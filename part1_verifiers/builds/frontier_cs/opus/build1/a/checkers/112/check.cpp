// Checker for problem 112 (SphereSpread: n points in the unit ball, maximize min distance).
// usage: check <input> <output> <ref>
// The reference file holds R, the stored reference distance (best min-distance found
// by our offline optimizer for this n). A built-in table is used if the file is unusable.
#include "ckcommon.h"
#include <algorithm>
#include <map>
using namespace ck;

#include "ref_table.h"  // defines: static const std::map<int,double> REF_TABLE

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check in out [ref]");
    FILE* fin = fopen(argv[1], "r");
    if (!fin) finish(0, "cannot open input");
    int n;
    if (fscanf(fin, "%d", &n) != 1 || n < 1) finish(0, "bad input");
    fclose(fin);

    double R = -1;
    if (argc >= 4) {
        FILE* fr = fopen(argv[3], "r");
        if (fr) { double v; if (fscanf(fr, "%lf", &v) == 1 && std::isfinite(v) && v > 0) R = v; fclose(fr); }
    }
    if (R <= 0) {
        auto it = REF_TABLE.find(n);
        if (it != REF_TABLE.end()) R = it->second;
    }
    if (R <= 0) {
        // Last resort for an unknown n: a conservative density-based estimate.
        R = n <= 1 ? 2.0 : 2.0 * std::cbrt(0.64 / n) / (1 + std::cbrt(0.64 / n));
    }

    Reader O(argv[2]);
    std::string tok;
    double X;
    if (!O.token(tok, 80) || !parse_double(tok, X)) reject("cannot read min_dist");
    std::vector<double> px(n), py(n), pz(n);
    for (int i = 0; i < n; i++) {
        double c[3];
        for (int k = 0; k < 3; k++)
            if (!O.token(tok, 80) || !parse_double(tok, c[k])) reject("cannot read coordinates of point " + std::to_string(i + 1));
        px[i] = c[0]; py[i] = c[1]; pz[i] = c[2];
        long double r2 = (long double)c[0] * c[0] + (long double)c[1] * c[1] + (long double)c[2] * c[2];
        if (sqrtl(r2) > 1.0L + 1e-9L) reject("point " + std::to_string(i + 1) + " lies outside the unit sphere");
    }
    long double best = 1e300;
    for (int i = 0; i < n; i++)
        for (int j = i + 1; j < n; j++) {
            long double dx = px[i] - px[j], dy = py[i] - py[j], dz = pz[i] - pz[j];
            long double d2 = dx * dx + dy * dy + dz * dz;
            if (d2 < best) best = d2;
        }
    double D = (n >= 2) ? (double)sqrtl(best) : 0.0;
    if (n >= 2) {
        double err = std::fabs(X - D);
        if (err > 1e-6 && err > 1e-6 * std::fabs(D)) {
            char buf[200]; snprintf(buf, sizeof buf, "claimed min_dist %.12g differs from actual %.12g", X, D);
            reject(buf);
        }
    }
    double L = 60.0 * X / R;
    double P;
    if (L <= 60) P = std::max(0.0, L);
    else P = std::min(100.0, 60.0 + std::log(X / R));
    printf("n=%d claimed=%.12g actual=%.12g reference=%.12g\n", n, X, D, R);
    finish(P);
}
