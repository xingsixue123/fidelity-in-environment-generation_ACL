// Checker for problem 42 (packing n unit squares in the smallest axis-parallel square).
// Usage: check <input> <contestant output> <reference>
// Reference file: "S <comparison side length s(n)>" (other keys are informational).
//
// Validity (eps = 1e-7):
//  * angles 0 <= a < 180 (exact), all numbers finite;
//  * containment: max outward violation of each square beyond [0,L]^2 <= eps;
//  * non-overlap: the penetration depth of two convex squares equals the minimum, over the four
//    edge normals, of the projected overlap; the pair is accepted iff that minimum is <= eps
//    (i.e. the signed boundary distance is >= -eps).
// Neighbour search: grid of cell 0.7; two centres in one cell are < 0.99 apart, so their inscribed
// circles overlap by > 0.01 and the squares overlap by more than eps -> reject immediately.
// Otherwise only pairs at most 3 cells apart (centre distance <= 2.1 > sqrt 2) can touch.
#include "cklib.h"
#include <vector>
#include <tuple>
using namespace ck;

int main(int argc, char** argv) {
    if (argc < 3) judgeError("usage: check in out ref");
    Reader in(argv[1]);
    if (!in.ok()) judgeError("cannot open input");
    long long n = inInt(in, "n");
    if (n < 1 || n > 10000000) judgeError("bad n");
    long long rt = (long long)std::sqrt((double)n);
    while (rt * rt > n) --rt;
    while ((rt + 1) * (rt + 1) <= n) ++rt;
    bool squareN = (rt * rt == n);
    double sref = 0;
    if (!squareN) {
        std::string v;
        if (argc >= 4 && refLookup(argv[3], "S", v) && parseReal(v, sref) && sref > 0) {
        } else judgeError("reference file missing S");
    }

    const double EPS = 1e-7;
    const double PI = std::acos(-1.0);
    Reader out(argv[2]);
    if (!out.ok()) reject("cannot open contestant output");
    double L = needReal(out, "L");
    std::vector<double> X(n), Y(n), C(n), Sn(n);
    for (long long i = 0; i < n; ++i) {
        X[i] = needReal(out, "x_i");
        Y[i] = needReal(out, "y_i");
        double a = needReal(out, "a_i");
        if (!(a >= 0.0 && a < 180.0)) reject("angle of square " + std::to_string(i + 1) + " not in [0,180)");
        double th = a * PI / 180.0;
        C[i] = std::cos(th);
        Sn[i] = std::sin(th);
    }
    needEOF(out);
    if (!(L > 0)) reject("L must be positive");
    if (L > 1e12) {
        // Any packing this loose scores below 60*s(n)/1e12 < 1e-7 points; report 0.
        finish(0.0, "L > 1e12: score rounds to 0");
    }

    // Containment.
    for (long long i = 0; i < n; ++i) {
        double h = 0.5 * (std::fabs(C[i]) + std::fabs(Sn[i]));
        double viol = std::max(std::max(h - X[i], X[i] + h - L), std::max(h - Y[i], Y[i] + h - L));
        if (viol > EPS) reject("square " + std::to_string(i + 1) + " sticks out of the container by " + std::to_string(viol));
    }

    // Grid bucketing.
    const double CELL = 0.7;
    std::vector<std::tuple<long long, long long, int>> cells(n);
    for (long long i = 0; i < n; ++i)
        cells[i] = std::make_tuple((long long)std::floor(X[i] / CELL), (long long)std::floor(Y[i] / CELL), (int)i);
    std::sort(cells.begin(), cells.end());
    for (long long k = 1; k < n; ++k)
        if (std::get<0>(cells[k]) == std::get<0>(cells[k - 1]) && std::get<1>(cells[k]) == std::get<1>(cells[k - 1]))
            reject("squares " + std::to_string(std::get<2>(cells[k - 1]) + 1) + " and " +
                   std::to_string(std::get<2>(cells[k]) + 1) + " overlap (centres closer than 0.99)");

    auto overlapOK = [&](int i, int j) -> bool {
        double dx = X[j] - X[i], dy = Y[j] - Y[i];
        double ax[4] = {C[i], -Sn[i], C[j], -Sn[j]};
        double ay[4] = {Sn[i], C[i], Sn[j], C[j]};
        double mn = 1e300;
        for (int t = 0; t < 4; ++t) {
            double wx = ax[t], wy = ay[t];
            double ri = 0.5 * (std::fabs(C[i] * wx + Sn[i] * wy) + std::fabs(-Sn[i] * wx + C[i] * wy));
            double rj = 0.5 * (std::fabs(C[j] * wx + Sn[j] * wy) + std::fabs(-Sn[j] * wx + C[j] * wy));
            double ov = ri + rj - std::fabs(dx * wx + dy * wy);
            if (ov < mn) mn = ov;
        }
        return mn <= EPS;
    };
    for (long long k = 0; k < n; ++k) {
        long long cx = std::get<0>(cells[k]), cy = std::get<1>(cells[k]);
        int i = std::get<2>(cells[k]);
        for (long long ddx = -3; ddx <= 3; ++ddx)
            for (long long ddy = -3; ddy <= 3; ++ddy) {
                auto key = std::make_tuple(cx + ddx, cy + ddy, -1);
                auto it = std::lower_bound(cells.begin(), cells.end(), key);
                if (it == cells.end() || std::get<0>(*it) != cx + ddx || std::get<1>(*it) != cy + ddy) continue;
                int j = std::get<2>(*it);
                if (j <= i) continue;
                if (!overlapOK(i, j))
                    reject("squares " + std::to_string(i + 1) + " and " + std::to_string(j + 1) + " overlap");
            }
    }

    char buf[200];
    if (squareN) {
        double lim = std::sqrt((double)n) + 1e-12;
        double P = (L <= lim) ? 100.0 : 0.0;
        std::snprintf(buf, sizeof buf, "OK square n: L=%.12f sqrt(n)=%lld", L, rt);
        finish(P, buf);
    }
    double Lx = 60.0 * sref / L;
    double P = (Lx <= 60.0) ? Lx : upperBand(sref / L);
    std::snprintf(buf, sizeof buf, "OK L=%.12f s(n)=%.12f", L, sref);
    finish(P, buf);
}
