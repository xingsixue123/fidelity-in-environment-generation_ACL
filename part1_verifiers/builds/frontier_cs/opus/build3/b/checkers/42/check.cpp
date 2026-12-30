// Checker for problem 42: pack n unit squares (arbitrary rotation) in a square of side L; minimize L.
#include "checklib.h"
#include <vector>
#include <cmath>
#include <unordered_map>
using namespace chk;

// Recorded comparison side lengths s(n) for n <= 100 (best known packings, E. Friedman's
// "Packing Unit Squares in Squares" survey table, as recalled; see DECISIONS.md).
static double sSmall(int n) {
    const double r2 = std::sqrt(2.0), r7 = std::sqrt(7.0);
    int k = (int)std::floor(std::sqrt((double)n) + 1e-9);
    if (k * k == n) return k;
    switch (n) {
        case 2: case 3: return 2;
        case 5: return 2 + 1 / r2;
        case 6: case 7: case 8: return 3;
        case 10: return 3 + 1 / r2;
        case 11: return 3.8771;
        case 12: case 13: case 14: case 15: return 4;
        case 17: return 4.6756;
        case 18: return 3.5 + r7 / 2;
        case 19: return 3 + 4 * r2 / 3;
        case 26: return 3.5 + 1.5 * r2;
        case 27: return 5 + 1 / r2;
        case 28: return 3 + 2 * r2;
        case 29: return 5.9344;
        case 37: return 6.5987;
        case 38: return 6 + 1 / r2;
        case 39: return 6.8189;
        case 40: return 6.8564;
        case 41: return 6.9473;
        case 50: return 7.5987;
        case 51: return 7.7044;
        case 52: return 7 + 1 / r2;
        case 53: return 7.8231;
        case 54: return 7.8488;
        case 55: return 7.9871;
        case 65: return 8.5434;
        case 66: return 8.6680;
        case 67: return 8 + 1 / r2;
        case 68: return 6 + 2 * r2;
        case 69: return 8.9121;
        case 70: return 8.9633;
        case 71: return 8.9852;
        case 82: return 9.5987;
        case 83: return 9.6815;
        case 84: return 9 + 1 / r2;
        case 85: return 9.7871;
        case 86: return 9.8520;
        case 87: return 9.8866;
        case 88: return 9.9346;
        case 89: return 9.9780;
        default: break;
    }
    // Remaining non-square n <= 100 with no known improvement: ceil(sqrt(n)).
    return k + 1;
}
static double sRef(long long n) {          // s(n) = 2*s(ceil(n/4)) for n > 100
    if (n <= 100) return sSmall((int)n);
    return 2.0 * sRef((n + 3) / 4);
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <input> <output> [reference]");
    Reader in; if (!in.open(argv[1], false)) finish(0, "INTERNAL ERROR: cannot open input");
    in.isOutput = false;
    long long n = in.readInt(1, 100000, "n");

    const double EPS = 1e-7;
    Reader out; if (!out.open(argv[2], true)) invalid("cannot open contestant output");
    double L = out.readDouble("L");
    if (!(L > 0)) invalid(fmt("container side L=%.17g must be positive", L));
    if (L > 1e12) {
        // Cell indices would overflow; such an L scores below 1e-6 points anyway.
        finish(0, fmt("L=%.6g is absurdly large (> 1e12); scored as 0", L));
    }
    std::vector<double> X(n), Y(n), C(n), S(n);
    const double PI = std::acos(-1.0);
    for (long long i = 0; i < n; ++i) {
        double x = out.readDouble("x_i"), y = out.readDouble("y_i"), a = out.readDouble("a_i");
        if (!(a >= 0.0 && a < 180.0)) invalid(fmt("square %lld: angle %.17g not in [0,180)", i + 1, a));
        double t = a * PI / 180.0;
        X[i] = x; Y[i] = y; C[i] = std::cos(t); S[i] = std::sin(t);
        // Containment: every vertex within [0,L]^2 up to EPS.
        double ux = 0.5 * C[i], uy = 0.5 * S[i], vx = -0.5 * S[i], vy = 0.5 * C[i];
        const int sg[4][2] = {{1, 1}, {1, -1}, {-1, 1}, {-1, -1}};
        for (auto& s : sg) {
            double px = x + s[0] * ux + s[1] * vx, py = y + s[0] * uy + s[1] * vy;
            double viol = std::max(std::max(-px, px - L), std::max(-py, py - L));
            if (!(viol <= EPS)) invalid(fmt("square %lld sticks out of the container by %.3g", i + 1, viol));
        }
    }
    out.expectEof();

    // Pairwise interior-disjointness via the separating-axis theorem. For two convex polygons the
    // signed boundary distance is >= -EPS iff some edge normal of either square has projection
    // gap >= -EPS (if they overlap, the penetration depth is the minimum overlap over these axes).
    auto gapOK = [&](long long i, long long j) {
        double ax[4][2] = {{C[i], S[i]}, {-S[i], C[i]}, {C[j], S[j]}, {-S[j], C[j]}};
        double dx = X[i] - X[j], dy = Y[i] - Y[j];
        for (auto& w : ax) {
            double hi = 0.5 * (std::fabs(C[i] * w[0] + S[i] * w[1]) + std::fabs(-S[i] * w[0] + C[i] * w[1]));
            double hj = 0.5 * (std::fabs(C[j] * w[0] + S[j] * w[1]) + std::fabs(-S[j] * w[0] + C[j] * w[1]));
            double gap = std::fabs(dx * w[0] + dy * w[1]) - hi - hj;
            if (gap >= -EPS) return true;
        }
        return false;
    };
    // Grid hash with cell size 1.5 > sqrt(2) (= max center distance of two touching squares).
    // Squares are inserted one at a time after being checked against earlier squares in the
    // 3x3 neighbourhood, so a cell never holds more than a handful of squares before the first
    // overlap is found (bounded work even on adversarial output).
    const double CS = 1.5;
    struct H { size_t operator()(const std::pair<long long, long long>& p) const {
        uint64_t z = (uint64_t)p.first * 0x9E3779B97F4A7C15ULL ^ ((uint64_t)p.second + 0x632BE59BD9B4E019ULL);
        z ^= z >> 31; z *= 0xBF58476D1CE4E5B9ULL; z ^= z >> 29; return (size_t)z; } };
    std::unordered_map<std::pair<long long, long long>, std::vector<int>, H> grid;
    grid.reserve((size_t)n * 2);
    for (long long i = 0; i < n; ++i) {
        long long cx = (long long)std::floor(X[i] / CS), cy = (long long)std::floor(Y[i] / CS);
        for (long long ddx = -1; ddx <= 1; ++ddx)
            for (long long ddy = -1; ddy <= 1; ++ddy) {
                auto it = grid.find({cx + ddx, cy + ddy});
                if (it == grid.end()) continue;
                for (int j : it->second)
                    if (!gapOK(i, j)) invalid(fmt("squares %d and %lld overlap", j + 1, i + 1));
            }
        grid[{cx, cy}].push_back((int)i);
    }

    long long k = (long long)std::floor(std::sqrt((double)n));
    while (k * k > n) --k;
    while ((k + 1) * (k + 1) <= n) ++k;
    if (k * k == n) {
        bool hit = (L <= std::sqrt((double)n) + 1e-12);
        finish(hit ? 100.0 : 0.0, fmt("OK (square n) L=%.12f target sqrt(n)=%lld", L, k));
    }
    double s = sRef(n);
    double Lx = 60.0 * s / L;
    double P = bandScore(Lx, s / L);
    finish(P, fmt("OK L=%.12f s(n)=%.12f", L, s));
}
