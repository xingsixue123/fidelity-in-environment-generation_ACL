// Checker for problem 42: n unit squares (rotatable) in a square container of side L.
// usage: check <input> <output> <ref>
// ref file: first token = s(n), the comparison side length (ignored for square n).
//
// Validity (eps = 1e-7):
//  * containment: every vertex within [-eps, L+eps]^2
//  * non-overlap: penetration depth <= eps, i.e. the maximum separating-axis gap
//    over the 4 edge normals of the two squares is >= -eps (for convex polygons the
//    minimum translation distance equals minus that maximum when they intersect)
//  * angles: 0 <= a < 180 (exact)
#include "tok.h"
#include <vector>
#include <algorithm>
#include <cmath>
using namespace chk;

static const double EPS = 1e-7;

int main(int argc, char** argv) {
    if (argc < 3) invalid("usage: check in out [ref]");
    Reader in;
    if (!in.open(argv[1])) invalid("cannot open input");
    long long n;
    if (!in.readInt(n, 1, 100000)) invalid("bad n in input");
    long long rt = (long long)std::llround(std::sqrt((double)n));
    bool isSquare = (rt * rt == n);

    double sref = 0;
    if (!isSquare) {
        Reader ref;
        if (!ref.open(argv[3]) || !ref.readDouble(sref) || !(sref > 0)) {
            printf("reference file missing or invalid (need s(n) > 0)\n");
            finish(0.0);
        }
    }

    Reader out;
    if (!out.open(argv[2])) invalid("cannot open contestant output");
    double L;
    if (!out.readDouble(L)) invalid("first token must be a finite real L");
    std::vector<double> X(n), Y(n), C(n), S(n);
    char msg[256];
    for (long long i = 0; i < n; i++) {
        double x, y, a;
        if (!out.readDouble(x) || !out.readDouble(y) || !out.readDouble(a)) {
            snprintf(msg, sizeof msg, "square %lld: missing or non-finite number", i + 1);
            invalid(msg);
        }
        if (!(a >= 0.0 && a < 180.0)) {
            snprintf(msg, sizeof msg, "square %lld: angle %.17g not in [0,180)", i + 1, a);
            invalid(msg);
        }
        double rad = a * (M_PI / 180.0);
        X[i] = x; Y[i] = y; C[i] = std::cos(rad); S[i] = std::sin(rad);
    }
    if (out.hasMore()) invalid("extra tokens after the n squares");

    // containment: half-extent along x and y is 0.5(|cos|+|sin|)
    for (long long i = 0; i < n; i++) {
        double h = 0.5 * (std::fabs(C[i]) + std::fabs(S[i]));
        double viol = std::max(std::max(-(X[i] - h), (X[i] + h) - L), std::max(-(Y[i] - h), (Y[i] + h) - L));
        if (!(viol <= EPS)) {
            snprintf(msg, sizeof msg, "square %lld sticks out of the container by %.3e", i + 1, viol);
            invalid(msg);
        }
    }
    // Here every centre lies in [-eps-0.5, L+eps+0.5]; L >= 1 - 2eps necessarily.
    if (L > 1e13) {
        // Score would be < 1e-8 points anyway (s(n) < 1000); avoid giant grids.
        finish(0.0, "L > 1e13: valid-or-not, the score rounds to 0");
    }

    // broad phase: grid with cell size CS >= sqrt(2) (+margin); squares can only
    // overlap if their centres are closer than sqrt(2).
    const double CS = 1.5;
    typedef std::pair<long long, long long> Cell;
    std::vector<std::pair<Cell, int>> keyed(n);
    auto cellOf = [&](double v) { return (long long)std::floor((v + 1.0) / CS); };
    for (long long i = 0; i < n; i++) keyed[i] = {Cell(cellOf(X[i]), cellOf(Y[i])), (int)i};
    std::sort(keyed.begin(), keyed.end());
    // density guard: a 1.5x1.5 cell can hold at most ~9 centres of disjoint unit
    // squares (they all lie inside a 2.92x2.92 box); more implies an overlap.
    {
        size_t i = 0;
        while (i < keyed.size()) {
            size_t j = i;
            while (j < keyed.size() && keyed[j].first == keyed[i].first) j++;
            if (j - i > 12) invalid("too many squares crowd one small region: overlap");
            i = j;
        }
    }
    auto sepOK = [&](int i, int j) -> bool {
        double dx = X[j] - X[i], dy = Y[j] - Y[i];
        if (dx * dx + dy * dy >= 2.0 + 1e-6) return true;  // circumcircles disjoint
        // axes: (C,S) and (-S,C) of each square
        double ax[4][2] = {{C[i], S[i]}, {-S[i], C[i]}, {C[j], S[j]}, {-S[j], C[j]}};
        double best = -1e300;
        for (int k = 0; k < 4; k++) {
            double wx = ax[k][0], wy = ax[k][1];
            double d = std::fabs(dx * wx + dy * wy);
            double ri = 0.5 * (std::fabs(C[i] * wx + S[i] * wy) + std::fabs(-S[i] * wx + C[i] * wy));
            double rj = 0.5 * (std::fabs(C[j] * wx + S[j] * wy) + std::fabs(-S[j] * wx + C[j] * wy));
            double gap = d - ri - rj;
            if (gap > best) best = gap;
        }
        return best >= -EPS;
    };
    for (size_t p = 0; p < keyed.size(); p++) {
        int i = keyed[p].second;
        long long cx = cellOf(X[i]), cy = cellOf(Y[i]);
        for (long long ddx = -1; ddx <= 1; ddx++)
            for (long long ddy = -1; ddy <= 1; ddy++) {
                Cell key(cx + ddx, cy + ddy);
                auto it = std::lower_bound(keyed.begin(), keyed.end(), std::make_pair(key, -1));
                for (; it != keyed.end() && it->first == key; ++it) {
                    int j = it->second;
                    if (j <= i) continue;
                    if (!sepOK(i, j)) {
                        snprintf(msg, sizeof msg, "squares %d and %d overlap", i + 1, j + 1);
                        invalid(msg);
                    }
                }
            }
    }

    double P;
    if (isSquare) {
        P = (L <= std::sqrt((double)n) + 1e-12) ? 100.0 : 0.0;
        snprintf(msg, sizeof msg, "OK square n=%lld L=%.12f target=%lld", n, L, rt);
    } else {
        double x = L;
        if (x == 0) P = 100.0;  // unreachable for valid output (L >= 1 - 2eps)
        else {
            double Lx = 60.0 * sref / x;
            P = bandScore(Lx, sref / x);
        }
        snprintf(msg, sizeof msg, "OK n=%lld L=%.12f s(n)=%.12f", n, L, sref);
    }
    finish(P, msg);
}
