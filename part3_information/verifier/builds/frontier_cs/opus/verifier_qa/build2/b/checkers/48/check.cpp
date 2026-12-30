// Checker for problem 48: packing n equal spheres in the unit cube (maximise the radius).
#include "checklib.h"

using namespace chk;

// Exact integer ceil(cube root of n).
static long long ceilCbrt(long long n) {
    long long k = (long long)std::cbrt((double)n);
    if (k < 1) k = 1;
    while (k > 1 && (k - 1) * (k - 1) * (k - 1) >= n) --k;
    while (k * k * k < n) ++k;
    return k;
}

// Stored values (12-decimal rounding of the owner's formulas), precomputed with exact decimal
// arithmetic for the official n.  Other n fall back to the formula.
static void references(long long n, double &B, double &R, std::string &Bs, std::string &Rs) {
    static const struct {
        long long n;
        const char *B, *R;
    } T[] = {{2, "0.250000000000", "0.445449359070"},    {5, "0.250000000000", "0.328209893973"},
             {8, "0.250000000000", "0.280615512077"},    {13, "0.166666666667", "0.238686150077"},
             {24, "0.166666666667", "0.194567929057"},   {35, "0.125000000000", "0.171574334157"},
             {48, "0.125000000000", "0.154428667632"},   {64, "0.125000000000", "0.140307756039"},
             {100, "0.100000000000", "0.120913558756"},  {171, "0.083333333333", "0.101113614064"},
             {256, "0.071428571429", "0.088388347648"},  {375, "0.062500000000", "0.077827171623"},
             {729, "0.055555555556", "0.062359002684"},  {1024, "0.045454545455", "0.055681169884"},
             {4096, "0.031250000000", "0.035076939010"}};
    for (auto &t : T)
        if (t.n == n) {
            Bs = t.B;
            Rs = t.R;
            B = std::strtod(t.B, nullptr);
            R = std::strtod(t.R, nullptr);
            return;
        }
    char buf[64];
    long double b = 1.0L / (2.0L * (long double)ceilCbrt(n));
    std::snprintf(buf, sizeof buf, "%.12Lf", b);
    Bs = buf;
    long double r = std::pow(4.0L * std::sqrt(2.0L) * (long double)n, -1.0L / 3.0L);
    std::snprintf(buf, sizeof buf, "%.12Lf", r);
    Rs = buf;
    B = std::strtod(Bs.c_str(), nullptr);
    R = std::strtod(Rs.c_str(), nullptr);
}

int main(int argc, char **argv) {
    usageCheck(argc);
    Reader in(argv[1]);
    long long n;
    if (!in.readLooseInt(n) || n < 2 || n > 1000000) finish(0.0, "bad test input");
    double B, R;
    std::string Bs, Rs;
    references(n, B, R, Bs, Rs);

    Reader out(argv[2]);
    checkOutputFile(out);
    std::vector<double> P3(3 * n);
    for (long long i = 0; i < 3 * n; ++i) {
        int st = out.readReal(P3[i]);
        if (st != TOK_OK) reject(fmt("centre %lld: missing or malformed coordinate", i / 3 + 1));
        if (!(P3[i] >= -1e-12 && P3[i] <= 1.0 + 1e-12))
            reject(fmt("centre %lld: coordinate %.17g outside [0,1]", i / 3 + 1, P3[i]));
    }
    if (!out.atEOF()) reject("extra content after the n centres");

    // r(C) = min( 1/2 * min_{i!=j} |ci-cj| , min_i dist(ci, boundary) ), in double precision.
    double wall = 1e300;
    for (long long i = 0; i < n; ++i)
        for (int d = 0; d < 3; ++d) {
            double v = P3[3 * i + d];
            wall = std::min(wall, std::min(v, 1.0 - v));
        }
    double best2 = 1e300;
    for (long long i = 0; i < n; ++i) {
        const double xi = P3[3 * i], yi = P3[3 * i + 1], zi = P3[3 * i + 2];
        for (long long j = i + 1; j < n; ++j) {
            double dx = xi - P3[3 * j], dy = yi - P3[3 * j + 1], dz = zi - P3[3 * j + 2];
            double d2 = dx * dx + dy * dy + dz * dz;
            if (d2 < best2) best2 = d2;
        }
    }
    double rho = std::min(0.5 * std::sqrt(best2), wall);

    double P;
    if (R <= B + 1e-15) {
        P = (rho + 1e-18 >= R) ? 60.0 : 0.0;
    } else {
        double low = 60.0 * std::max(0.0, (rho - B) / (R - B));
        P = bandScore(low, rho / R);
    }
    finish(P, fmt("OK: n=%lld rho=%.15f B=%s R=%s", n, rho, Bs.c_str(), Rs.c_str()));
}
