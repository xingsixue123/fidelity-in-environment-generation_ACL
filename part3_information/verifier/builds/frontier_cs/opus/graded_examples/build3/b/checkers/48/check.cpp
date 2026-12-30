// Checker for problem 48: n congruent spheres in the unit cube.
// usage: check <input> <output> <ref>
// ref file (optional): "B R" baseline and comparison radii.  When absent they
// are derived from n:  B = 1/(2*ceil(cbrt(n)))  (cubic grid),
//                      R = (4*sqrt(2)*n)^(-1/3)  (FCC density over the cube).
#include "chk.h"
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 3) reject("usage: check in out [ref]");
    std::vector<std::string> in = readAllTokens(argv[1], 4);
    long long n;
    if (in.empty() || !Reader::parseInt(in[0], n) || n < 1 || n > 2000000) reject("bad input");

    long long k = 1;
    while (k * k * k < n) k++;
    double B = 1.0 / (2.0 * (double)k);
    double R = std::pow(1.0 / (4.0 * std::sqrt(2.0) * (double)n), 1.0 / 3.0);
    if (argc >= 4) {
        std::vector<std::string> rf = readAllTokens(argv[3], 4);
        double b2, r2;
        if (rf.size() >= 2 && Reader::parseDouble(rf[0], b2) && Reader::parseDouble(rf[1], r2) && r2 > 0) {
            B = b2;
            R = r2;
        }
    }

    Reader out;
    if (!out.open(argv[2])) reject("cannot open output");
    std::vector<double> P((size_t)n * 3);
    for (long long i = 0; i < 3 * n; i++) {
        double v;
        if (!out.readDouble(v)) reject("fewer than n triples or a non-finite / malformed number");
        if (v < -1e-12 || v > 1.0 + 1e-12) reject("coordinate outside [0,1]");
        P[(size_t)i] = v;
    }
    if (!out.atEOF()) reject("extra data after n triples");

    double wall = INFINITY;
    for (long long i = 0; i < 3 * n; i++) {
        double v = P[(size_t)i];
        wall = std::min(wall, std::min(v, 1.0 - v));
    }
    double md2 = INFINITY;
    for (long long i = 0; i < n; i++) {
        const double* p = &P[(size_t)i * 3];
        for (long long j = i + 1; j < n; j++) {
            const double* q = &P[(size_t)j * 3];
            double dx = p[0] - q[0], dy = p[1] - q[1], dz = p[2] - q[2];
            double d2 = dx * dx + dy * dy + dz * dz;
            if (d2 < md2) md2 = d2;
        }
    }
    double rho = std::min(0.5 * std::sqrt(md2), wall);
    double pts;
    if (R <= B + 1e-15) {
        pts = (rho + 1e-18 >= R) ? 60.0 : 0.0;
    } else {
        double L = 60.0 * std::max(0.0, (rho - B) / (R - B));
        pts = (L <= 60.0) ? L : upperMax(rho, R);
    }
    char buf[160];
    std::snprintf(buf, sizeof buf, "valid: rho=%.15g B=%.15g R=%.15g", rho, B, R);
    finish(pts, buf);
}
