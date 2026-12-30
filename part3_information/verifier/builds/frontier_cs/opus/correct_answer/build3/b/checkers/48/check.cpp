// Checker for problem 48 (n congruent spheres in the unit cube, maximise the common radius).
// Usage: check <input> <contestant output> <reference>
// Reference file: "B <baseline radius>" and "R <comparison radius>".
//
// rho = min( 0.5 * min_{i<j} |c_i - c_j| , min_i dist(c_i, faces) ), computed in double precision.
// Output must be exactly 3n finite reals, each coordinate in [-1e-12, 1 + 1e-12].
#include "cklib.h"
#include <vector>
#include <numeric>
using namespace ck;

int main(int argc, char** argv) {
    if (argc < 3) judgeError("usage: check in out ref");
    Reader in(argv[1]);
    if (!in.ok()) judgeError("cannot open input");
    long long n = inInt(in, "n");
    if (n < 2 || n > 1000000) judgeError("bad n");
    double B = 0, R = 0;
    {
        std::string v;
        if (argc >= 4 && refLookup(argv[3], "B", v) && parseReal(v, B) && refLookup(argv[3], "R", v) && parseReal(v, R)) {
        } else judgeError("reference file must contain B and R");
    }

    Reader out(argv[2]);
    if (!out.ok()) reject("cannot open contestant output");
    std::vector<double> P(3 * n);
    for (long long i = 0; i < 3 * n; ++i) {
        std::string t;
        int st = out.token(t, 512);
        if (st == 0) reject("expected exactly n = " + std::to_string(n) + " triples, output ended after " +
                            std::to_string(i) + " numbers");
        double v;
        if (st == 2 || !parseReal(t, v)) reject("bad real number: '" + t.substr(0, 40) + "'");
        if (v < -1e-12 || v > 1.0 + 1e-12) reject("coordinate " + t.substr(0, 40) + " outside [0,1]");
        P[i] = v;
    }
    if (!out.atEOF()) reject("more than n triples / extra text in output");

    double face = 1e300;
    for (long long i = 0; i < n; ++i)
        for (int k = 0; k < 3; ++k) {
            double c = P[3 * i + k];
            face = std::min(face, std::min(c, 1.0 - c));
        }
    double best2 = 1e300;   // min squared distance
    if (n <= 30000) {
        for (long long i = 0; i < n; ++i) {
            const double xi = P[3 * i], yi = P[3 * i + 1], zi = P[3 * i + 2];
            for (long long j = i + 1; j < n; ++j) {
                double dx = xi - P[3 * j], dy = yi - P[3 * j + 1], dz = zi - P[3 * j + 2];
                double d2 = dx * dx + dy * dy + dz * dz;
                if (d2 < best2) best2 = d2;
            }
        }
    } else {
        // sweep over x-sorted order, only comparing points with |dx| < current best distance
        std::vector<int> ord(n);
        std::iota(ord.begin(), ord.end(), 0);
        std::sort(ord.begin(), ord.end(), [&](int a, int b) { return P[3 * a] < P[3 * b]; });
        for (long long a = 0; a < n; ++a) {
            int i = ord[a];
            for (long long b = a - 1; b >= 0; --b) {
                int j = ord[b];
                double dx = P[3 * i] - P[3 * j];
                if (dx * dx >= best2) break;
                double dy = P[3 * i + 1] - P[3 * j + 1], dz = P[3 * i + 2] - P[3 * j + 2];
                double d2 = dx * dx + dy * dy + dz * dz;
                if (d2 < best2) best2 = d2;
            }
        }
    }
    double rho = std::min(0.5 * std::sqrt(best2), face);

    double Pts;
    if (R <= B + 1e-15) {
        Pts = (rho + 1e-18 >= R) ? 60.0 : 0.0;
    } else {
        double Lx = 60.0 * std::max(0.0, (rho - B) / (R - B));
        if (Lx <= 60.0) Pts = Lx;
        else Pts = (rho > 0 && R > 0) ? upperBand(rho / R) : 60.0;
    }
    char buf[200];
    std::snprintf(buf, sizeof buf, "OK rho=%.17g B=%.17g R=%.17g", rho, B, R);
    finish(Pts, buf);
}
