// Checker for 48: n equal spheres in the unit cube; radius inferred from the centers
// reference file: "B R" (baseline radius, comparison radius). Defaults (identical to the stored values inferred from the
// owner's graded examples): B = 1/(2*ceil(cbrt(n))) (simple cubic lattice), R = (1/(4*sqrt(2)*n))^(1/3) (FCC density bound).
#include "tok.h"
#include <vector>
#include <algorithm>

int main(int argc, char** argv) {
    if (argc < 3) { printf("usage\nPOINTS 0\n"); return 0; }
    long long n;
    {
        FILE* f = fopen(argv[1], "r");
        if (!f || fscanf(f, "%lld", &n) != 1 || n < 2) { printf("bad input\nPOINTS 0\n"); return 0; }
        fclose(f);
    }
    double B = -1, R = -1;
    if (argc >= 4) {
        FILE* g = fopen(argv[3], "r");
        if (g) {
            double b, r;
            if (fscanf(g, "%lf %lf", &b, &r) == 2 && b > 0 && r > 0) { B = b; R = r; }
            fclose(g);
        }
    }
    if (B <= 0) {
        long long k = 1;
        while (k * k * k < n) k++;
        B = 1.0 / (2.0 * k);
        R = cbrt(1.0 / (4.0 * sqrt(2.0) * (double)n));
    }
    Tok t;
    if (!t.open(argv[2])) fail("cannot open output");
    std::vector<double> P(3 * n);
    char b[96];
    const double TOL = 1e-12;
    double wall = 1e18;
    for (long long i = 0; i < n; i++)
        for (int d = 0; d < 3; d++) {
            double v;
            int r = t.next(b, sizeof b);
            if (r != 1 || !parseD(b, v)) fail("missing / malformed coordinate");
            if (v < -TOL || v > 1.0 + TOL) fail("coordinate outside [0,1]");
            P[3 * i + d] = v;
            wall = std::min(wall, std::min(v, 1.0 - v));
        }
    if (!t.atEof()) fail("extra tokens after n triples");
    double md2 = 1e18;
    for (long long i = 0; i < n; i++) {
        const double* a = &P[3 * i];
        for (long long j = i + 1; j < n; j++) {
            const double* c = &P[3 * j];
            double dx = a[0] - c[0], dy = a[1] - c[1], dz = a[2] - c[2];
            double d2 = dx * dx + dy * dy + dz * dz;
            if (d2 < md2) md2 = d2;
        }
    }
    double rho = std::min(0.5 * sqrt(md2), wall);
    double pts;
    if (R <= B + 1e-15) pts = (rho + 1e-18 >= R) ? 60.0 : 0.0;
    else {
        double L = 60.0 * std::max(0.0, (rho - B) / (R - B));
        if (L <= 60.0) pts = L;
        else pts = std::min(100.0, 60.0 + log(rho / R));
    }
    printf("n=%lld rho=%.12f B=%.9f R=%.9f\n", n, rho, B, R);
    emit(pts);
    return 0;
}
