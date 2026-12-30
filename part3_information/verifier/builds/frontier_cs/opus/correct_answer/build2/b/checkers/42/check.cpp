// Checker for problem 42: pack n unit squares (any rotation) in the smallest square.
#include "checker_common.h"
#include <unordered_map>
using namespace chk;

namespace {

// Comparison side lengths s(n) for 1 <= n <= 100 (best known packings of
// unit squares in a square, reconstructed; exact closed forms where known).
double baseTable(int n) {
    const double r2 = std::sqrt(2.0);
    static double t[101];
    static bool init = false;
    if (!init) {
        for (int i = 1; i <= 100; ++i) t[i] = std::ceil(std::sqrt((double)i) - 1e-12);
        t[5] = 2 + 1 / r2;
        t[10] = 3 + 1 / r2;
        t[11] = 3.8772;
        t[17] = 4.6756;
        t[18] = 3.5 + std::sqrt(7.0) / 2;
        t[19] = 3 + 4 * r2 / 3;
        t[26] = 3.5 + 1.5 * r2;
        t[27] = 5 + 1 / r2;
        t[28] = 3 + 2 * r2;
        t[29] = 5.9344;
        t[37] = 6.5987; t[38] = 6 + 1 / r2; t[39] = 6.8189; t[40] = 6.8562; t[41] = 6.9473;
        t[50] = 7.5987; t[51] = 7.7044; t[52] = 7.8231; t[53] = 7.8562; t[54] = 7.9473; t[55] = 7.9871;
        t[65] = 8.5987; t[66] = 8.7044; t[67] = 8.8231; t[68] = 8.8562; t[69] = 8.9121; t[70] = 8.9633;
        t[71] = 8.9871;
        t[82] = 9.5987; t[83] = 9.7044; t[84] = 9.8231; t[85] = 9.8520; t[86] = 9.8862; t[87] = 9.9018;
        t[88] = 9.9633; t[89] = 9.9871;
        init = true;
    }
    return t[n];
}
double sRef(long long n) {
    if (n <= 100) return baseTable((int)n);
    return 2.0 * sRef((n + 3) / 4);
}

struct Sq { double x, y, c, s, h; };

// Penetration depth via separating axes (exact for convex polygons in 2D):
// min over the 4 face normals of (ra + rb - |d . axis|).
double depth(const Sq& A, const Sq& B) {
    double dx = B.x - A.x, dy = B.y - A.y;
    double axes[4][2] = {{A.c, A.s}, {-A.s, A.c}, {B.c, B.s}, {-B.s, B.c}};
    double best = 1e300;
    for (auto& ax : axes) {
        double dist = std::fabs(dx * ax[0] + dy * ax[1]);
        double ra = 0.5 * (std::fabs(A.c * ax[0] + A.s * ax[1]) + std::fabs(-A.s * ax[0] + A.c * ax[1]));
        double rb = 0.5 * (std::fabs(B.c * ax[0] + B.s * ax[1]) + std::fabs(-B.s * ax[0] + B.c * ax[1]));
        best = std::min(best, ra + rb - dist);
    }
    return best;
}

void run(const char* inP, const char* outP, const char*) {
    Reader in(inP);
    if (!in.ok()) finish(0, "cannot open input");
    long long n = needInt(in, "n");
    if (n < 1 || n > 1000000) finish(0, "bad input");

    Reader out(outP);
    if (!out.ok()) reject("cannot open output");
    double L = needReal(out, "L");
    const double EPS = 1e-7;
    const double PI = std::acos(-1.0);
    std::vector<Sq> q((size_t)n);
    for (long long i = 0; i < n; ++i) {
        double x = needReal(out, "x_i"), y = needReal(out, "y_i"), a = needReal(out, "a_i");
        if (!(a >= 0.0 && a < 180.0)) reject("angle out of [0,180) for square " + std::to_string(i + 1));
        double th = a * PI / 180.0;
        Sq s;
        s.x = x; s.y = y; s.c = std::cos(th); s.s = std::sin(th);
        s.h = 0.5 * (std::fabs(s.c) + std::fabs(s.s));
        double viol = std::max(std::max(s.h - x, x + s.h - L), std::max(s.h - y, y + s.h - L));
        if (viol > EPS) reject("square " + std::to_string(i + 1) + " is not inside [0,L]^2");
        q[i] = s;
    }
    needEnd(out);
    if (L > 1e9) finish(0, "valid but L > 1e9; score is negligible (reported as 0)");

    // Squares can only overlap if their centres are closer than sqrt(2).
    const double CS = 1.5;
    auto key = [](long long cx, long long cy) { return (unsigned long long)(cx + 4) * 2000000011ULL + (unsigned long long)(cy + 4); };
    std::unordered_map<unsigned long long, std::vector<int>> grid;
    grid.reserve((size_t)n * 2);
    std::vector<long long> cxs((size_t)n), cys((size_t)n);
    for (long long i = 0; i < n; ++i) {
        cxs[i] = (long long)std::floor(q[i].x / CS);
        cys[i] = (long long)std::floor(q[i].y / CS);
        grid[key(cxs[i], cys[i])].push_back((int)i);
    }
    long long checks = 0;
    for (long long i = 0; i < n; ++i) {
        for (long long ddx = -1; ddx <= 1; ++ddx)
            for (long long ddy = -1; ddy <= 1; ++ddy) {
                auto it = grid.find(key(cxs[i] + ddx, cys[i] + ddy));
                if (it == grid.end()) continue;
                for (int j : it->second) {
                    if (j <= i) continue;
                    double dx = q[j].x - q[i].x, dy = q[j].y - q[i].y;
                    if (dx * dx + dy * dy >= 2.0 + 1e-6) continue;
                    if (++checks > 300000000LL) reject("too many close pairs");
                    if (depth(q[i], q[j]) > EPS)
                        reject("squares " + std::to_string(i + 1) + " and " + std::to_string(j + 1) + " overlap");
                }
            }
    }

    double P, Lw = 0, s = 0;
    long long rt = (long long)std::llround(std::sqrt((double)n));
    while (rt * rt > n) --rt;
    while ((rt + 1) * (rt + 1) <= n) ++rt;
    if (rt * rt == n) {
        P = (L <= std::sqrt((double)n) + 1e-12) ? 100.0 : 0.0;
    } else {
        s = sRef(n);
        if (L <= 0) P = 100;  // unreachable: containment forces L >= 1
        else {
            Lw = 60.0 * s / L;
            P = bandScore(Lw, s / L);
        }
    }
    char msg[256];
    std::snprintf(msg, sizeof msg, "OK L=%.12f n=%lld s(n)=%.6f lowband=%.6f pairs=%lld", L, n, s, Lw, checks);
    finish(P, msg);
}

}  // namespace

CHECKER_MAIN(run)
