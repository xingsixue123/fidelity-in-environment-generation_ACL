// Checker for problem 48: n equal spheres in the unit cube.
// Usage: check <input> <contestant output> <reference file>
// Reference file: "B R" (baseline radius, comparison radius).
#include "tok.h"
#include <vector>
#include <algorithm>

// Statement: "any standard real-number format parseable by C/C++" -> accept
// everything strtod accepts as a full token (incl. hex floats), but only finite values.
static bool parseReal(const std::string& t, double& v) {
    if (t.empty()) return false;
    for (char ch : t) {
        bool ok = (ch >= '0' && ch <= '9') || ch == '+' || ch == '-' || ch == '.' ||
                  ch == 'e' || ch == 'E' || ch == 'x' || ch == 'X' || ch == 'p' || ch == 'P' ||
                  (ch >= 'a' && ch <= 'f') || (ch >= 'A' && ch <= 'F');
        if (!ok) return false;
    }
    char* end = nullptr;
    v = strtod(t.c_str(), &end);
    if (end != t.c_str() + t.size()) return false;
    return std::isfinite(v);
}

int main(int argc, char** argv) {
    if (argc < 4) chk::invalid("usage: check in out ref");

    // ---- input ----
    chk::Reader in;
    if (!in.open(argv[1])) chk::invalid("cannot open input");
    long long n;
    if (!in.readInt(n, 1, 1000000)) chk::invalid("bad input n");

    // ---- reference ----
    chk::Reader rf;
    double B = 0, R = 0;
    if (!rf.open(argv[3]) || !rf.readDouble(B) || !rf.readDouble(R) || !(R > 0) || !(B >= 0)) {
        printf("ERROR: missing/invalid reference file (need 'B R')\n");
        chk::finish(0.0);
    }

    // ---- contestant output ----
    chk::Reader out;
    if (!out.open(argv[2])) chk::invalid("cannot open output");
    std::vector<double> c((size_t)n * 3);
    for (long long i = 0; i < 3 * n; i++) {
        double v;
        std::string t;
        if (!out.next(t)) {
            char msg[128];
            snprintf(msg, sizeof msg, "expected %lld numbers, got fewer (or token too long) at #%lld", 3 * n, i + 1);
            chk::invalid(msg);
        }
        if (!parseReal(t, v)) {
            char msg[160];
            snprintf(msg, sizeof msg, "token #%lld is not a finite real number", i + 1);
            chk::invalid(msg);
        }
        if (v < -1e-12 || v > 1.0 + 1e-12) {
            char msg[160];
            snprintf(msg, sizeof msg, "coordinate #%lld = %.17g outside [0,1]", i + 1, v);
            chk::invalid(msg);
        }
        c[i] = v;
    }
    if (out.hasMore()) chk::invalid("extra output after n triples");

    // ---- radius ----
    double wall = 1e300;
    for (long long i = 0; i < 3 * n; i++) {
        wall = std::min(wall, c[i]);
        wall = std::min(wall, 1.0 - c[i]);
    }
    double best2 = 1e300;  // min squared pair distance
    // Sort indices by x to allow pruning (exact result, just faster).
    std::vector<int> idx(n);
    for (int i = 0; i < n; i++) idx[i] = i;
    std::sort(idx.begin(), idx.end(), [&](int a, int b) { return c[3 * a] < c[3 * b]; });
    std::vector<double> X(n), Y(n), Z(n);
    for (int i = 0; i < n; i++) { X[i] = c[3 * idx[i]]; Y[i] = c[3 * idx[i] + 1]; Z[i] = c[3 * idx[i] + 2]; }
    for (int i = 0; i < n; i++) {
        for (int j = i + 1; j < n; j++) {
            double dx = X[j] - X[i];
            if (dx * dx > best2) break;
            double dy = Y[j] - Y[i], dz = Z[j] - Z[i];
            double d2 = dx * dx + dy * dy + dz * dz;
            if (d2 < best2) best2 = d2;
        }
    }
    double half = (n >= 2) ? 0.5 * std::sqrt(best2) : 1e300;
    double rho = std::min(half, wall);
    if (rho < 0) rho = 0;  // only possible for centers within the 1e-12 tolerance outside the cube

    printf("n=%lld rho=%.17g (half min dist=%.17g, min wall dist=%.17g) B=%.17g R=%.17g\n",
           n, rho, half, wall, B, R);

    double P;
    if (R <= B + 1e-15) {
        P = (rho + 1e-18 >= R) ? 60.0 : 0.0;
        printf("separate rule (R<=B): %s\n", P > 0 ? "reached R" : "below R");
    } else {
        double L = 60.0 * std::max(0.0, (rho - B) / (R - B));
        double r = rho / R;
        P = chk::bandScore(L, r);
        printf("L=%.12f r=%.12f\n", L, r);
    }
    chk::finish(P);
}
