// Problem 48: sphere packing in the unit cube. Usage: check <input> <output> <ref>   (ref: "B R")
#include "common.h"

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    long long n;
    {
        FILE* f = fopen(argv[1], "r");
        if (!f || fscanf(f, "%lld", &n) != 1 || n < 1 || n > 200000) finish(0, "bad input file");
        fclose(f);
    }
    double B = -1, R = -1;
    if (argc >= 4) {
        vector<string> rt;
        if (readRefTokens(argv[3], rt) && rt.size() >= 2) {
            double a, b;
            if (parseReal(rt[0], a) && parseReal(rt[1], b)) { B = a; R = b; }
        }
    }
    if (!(R > 0)) {   // fallback: simple cubic lattice for both (separate rule -> needs rho >= R)
        long long k = 1;
        while (k * k * k < n) ++k;
        B = R = 1.0 / (2.0 * k);
    }
    Buf ob = readFile(argv[2], 64u << 20);
    if (!ob.ok) fail("cannot open output");
    if (ob.tooBig) fail("output too large");
    Toks tk(ob);
    string_view t;
    vector<double> c(3 * n);
    for (long long i = 0; i < 3 * n; ++i) {
        if (!tk.next(t)) fail("fewer than 3n numbers");
        double v;
        if (!parseReal(t, v)) fail("not a finite real number");
        if (v < -1e-12 || v > 1.0 + 1e-12) fail("coordinate outside [0,1]");
        c[i] = v;
    }
    if (!tk.atEnd()) fail("extra tokens after 3n numbers");
    double wall = 1e300;
    for (long long i = 0; i < 3 * n; ++i) wall = min(wall, min(c[i], 1.0 - c[i]));
    double md2 = 1e300;
    // O(n^2) pair scan; sort by x to prune
    vector<int> ord(n);
    iota(ord.begin(), ord.end(), 0);
    sort(ord.begin(), ord.end(), [&](int a, int b) { return c[3 * a] < c[3 * b]; });
    for (long long ii = 0; ii < n; ++ii) {
        int a = ord[ii];
        for (long long jj = ii + 1; jj < n; ++jj) {
            int b = ord[jj];
            double dx = c[3 * b] - c[3 * a];
            if (dx * dx >= md2) break;
            double dy = c[3 * a + 1] - c[3 * b + 1], dz = c[3 * a + 2] - c[3 * b + 2];
            double d2 = dx * dx + dy * dy + dz * dz;
            if (d2 < md2) md2 = d2;
        }
    }
    double rho = wall;
    if (n >= 2) rho = min(rho, 0.5 * sqrt(md2));
    double P;
    if (R <= B + 1e-15) {
        P = (rho + 1e-18 >= R) ? 60.0 : 0.0;
    } else {
        double L = 60.0 * max(0.0, (rho - B) / (R - B));
        if (L <= 60.0) P = L;
        else P = min(100.0, 60.0 + log(rho / R));
    }
    char msg[300];
    snprintf(msg, sizeof msg, "valid: rho=%.12g B=%.12g R=%.12g", rho, B, R);
    finish(P, msg);
}
