// Problem 48: n equal spheres in the unit cube (maximize the common radius).
#include "common.h"
#include <algorithm>
using namespace chk;

static double round12(long double v) {
    char b[64];
    std::snprintf(b, sizeof b, "%.12Lf", v);
    return std::strtod(b, nullptr);
}

static long long icbrtCeil(long long n) {  // smallest k with k^3 >= n
    long long k = (long long)std::cbrt((double)n);
    while (k > 0 && (k - 1) * (k - 1) * (k - 1) >= n) k--;
    while (k * k * k < n) k++;
    return k;
}

int main(int argc, char** argv) {
    if (argc < 3) envError("usage: check <input> <output> [reference]");
    std::vector<std::string> in = readAllTokens(argv[1], 1);
    if (in.empty()) envError("cannot read n");
    long long n = std::atoll(in[0].c_str());
    if (n < 2 || n > 1000000) envError("n out of range");

    // Baseline B = 1/(2*ceil(cbrt n)) and comparison R = (4*sqrt(2)*n)^(-1/3), both rounded to
    // 12 decimals. The reference file stores the same two numbers ("B R"); if it is missing
    // they are recomputed here.
    double B = 0, R = 0;
    bool haveRef = false;
    if (argc >= 4) {
        std::vector<std::string> ref = readAllTokens(argv[3], 2);
        if (ref.size() == 2 && parseRealStrict(ref[0], B) && parseRealStrict(ref[1], R)) haveRef = true;
    }
    if (!haveRef) {
        B = round12(1.0L / (2.0L * (long double)icbrtCeil(n)));
        R = round12(std::pow(4.0L * std::sqrt(2.0L) * (long double)n, -1.0L / 3.0L));
    }

    if (n > 20000) envError("n too large for the O(n^2) radius computation");
    TokenReader out;
    out.what = "output";
    out.openOutput(argv[2]);
    std::vector<double> X((size_t)n), Y((size_t)n), Z((size_t)n);
    double rho = 1e300;
    for (long long i = 0; i < n; i++) {
        std::string id = std::to_string(i + 1);
        double c[3];
        for (int d = 0; d < 3; d++) {
            c[d] = readReal(out, std::string(1, "xyz"[d]) + "_" + id);
            if (c[d] < -1e-12 || c[d] > 1.0 + 1e-12)
                reject("centre " + id + " coordinate " + fmt(c[d], 17) + " outside [0,1]");
            rho = std::min(rho, std::min(c[d], 1.0 - c[d]));
        }
        X[(size_t)i] = c[0]; Y[(size_t)i] = c[1]; Z[(size_t)i] = c[2];
    }
    out.expectEnd();

    double best2 = 1e300;
    for (size_t i = 0; i < (size_t)n; i++) {
        double xi = X[i], yi = Y[i], zi = Z[i];
        for (size_t j = i + 1; j < (size_t)n; j++) {
            double dx = xi - X[j], dy = yi - Y[j], dz = zi - Z[j];
            double d2 = dx * dx + dy * dy + dz * dz;
            if (d2 < best2) best2 = d2;
        }
    }
    rho = std::min(rho, 0.5 * std::sqrt(best2));

    double P;
    if (R <= B + 1e-15) {
        P = (rho + 1e-18 >= R) ? 60.0 : 0.0;
    } else {
        double L = 60.0 * std::max(0.0, (rho - B) / (R - B));
        P = rho > 0 ? logBand(L, rho / R) : 0.0;
    }
    finish(P, "OK: radius = " + fmt(rho, 15) + ", B = " + fmt(B, 15) + ", R = " + fmt(R, 15));
}
