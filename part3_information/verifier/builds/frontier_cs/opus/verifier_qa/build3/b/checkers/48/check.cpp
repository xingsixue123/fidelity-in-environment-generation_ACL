// Checker for problem 48: n equal spheres in the unit cube (maximize the common radius).
#include <algorithm>
#include <exception>

#include "common.h"

using namespace chk;

// Value rounded to 12 decimal places, as stored with the tests.
static double round12(double v) {
    char b[64];
    std::snprintf(b, sizeof b, "%.12f", v);
    return std::strtod(b, nullptr);
}

static void run(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <input> <output> [reference]");
    std::vector<long long> in;
    if (!read_input_ints(argv[1], in) || in.empty()) finish(0, "cannot read input");
    const long long n = in[0];
    if (n < 2 || n > 1000000) finish(0, "input out of range");

    // B = 1/(2*ceil(cbrt(n))) with an exact integer cube-root ceiling; R = (4*sqrt(2)*n)^(-1/3).
    long long k = 1;
    while (k * k * k < n) ++k;
    const double B = round12(1.0 / (2.0 * static_cast<double>(k)));
    const double R = round12(std::pow(4.0 * std::sqrt(2.0) * static_cast<double>(n), -1.0 / 3.0));

    Output out(argv[2]);
    if (!out.ok()) reject("cannot open output");
    std::vector<double> c(static_cast<size_t>(3 * n));
    const double TOL = 1e-12;
    for (long long i = 0; i < n; ++i)
        for (int d = 0; d < 3; ++d) {
            const double v = out.next_real("coordinate");
            if (!(v >= -TOL && v <= 1.0 + TOL))
                reject("center " + std::to_string(i + 1) + " has a coordinate outside [0,1]");
            c[static_cast<size_t>(3 * i + d)] = v;
        }
    out.expect_end();

    // r(C) = min( 1/2 * min_{i!=j} |c_i - c_j| , min_i dist(c_i, boundary) ), in double precision.
    double face = 1e300;
    for (long long i = 0; i < 3 * n; ++i) {
        const double v = c[static_cast<size_t>(i)];
        face = std::min(face, std::min(v, 1.0 - v));
    }
    double best2 = 1e300;
    for (long long i = 0; i < n; ++i) {
        const double xi = c[3 * i], yi = c[3 * i + 1], zi = c[3 * i + 2];
        for (long long j = i + 1; j < n; ++j) {
            const double dx = xi - c[3 * j], dy = yi - c[3 * j + 1], dz = zi - c[3 * j + 2];
            const double d2 = dx * dx + dy * dy + dz * dz;
            if (d2 < best2) best2 = d2;
        }
    }
    const double rho = std::min(0.5 * std::sqrt(best2), face);

    double P;
    if (R <= B + 1e-15) {
        P = (rho + 1e-18 >= R) ? 60.0 : 0.0;
    } else {
        const double low = 60.0 * std::max(0.0, (rho - B) / (R - B));
        P = combine(low, rho / R);
    }
    char msg[256];
    std::snprintf(msg, sizeof msg, "OK n=%lld rho=%.15g B=%.12f R=%.12f", n, rho, B, R);
    finish(P, msg);
}

int main(int argc, char** argv) {
    try {
        run(argc, argv);
    } catch (const std::exception& e) {
        finish(0, std::string("checker error: ") + e.what());
    } catch (...) {
        finish(0, "checker error");
    }
    return 0;
}
