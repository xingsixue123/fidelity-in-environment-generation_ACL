// Checker for problem 42 (n unit squares in the smallest square container).
// usage: check <input> <contestant output> <reference file: s(n) comparison side length>
#include <bits/stdc++.h>
#include "tok.h"
using namespace std;

// Best-known side lengths s(n) for non-square n <= 100 (Friedman's "squares in squares" records,
// reproduced from memory; see DECISIONS.md). Used only if the reference file is missing.
static double tableS(long long n) {
    const double r2 = std::sqrt(2.0);
    static const map<int, double> T = {
        {2, 2}, {3, 2}, {5, 2 + 1 / r2}, {6, 3}, {7, 3}, {8, 3}, {10, 3 + 1 / r2}, {11, 3.8771},
        {12, 4}, {13, 4}, {14, 4}, {15, 4}, {17, 4.6756}, {18, 3.5 + std::sqrt(7.0) / 2}, {19, 3 + 4 * r2 / 3},
        {20, 5}, {21, 5}, {22, 5}, {23, 5}, {24, 5}, {26, 3.5 + 1.5 * r2}, {27, 5 + 1 / r2}, {28, 3 + 2 * r2},
        {29, 5.9344}, {30, 6}, {31, 6}, {32, 6}, {33, 6}, {34, 6}, {35, 6}, {37, 6.5987}, {38, 6 + 1 / r2},
        {39, 6.8189}, {40, 6.8740}, {41, 6.9473}, {42, 7}, {43, 7}, {44, 7}, {45, 7}, {46, 7}, {47, 7}, {48, 7},
        {50, 7.5987}, {51, 7.7044}, {52, 7 + 1 / r2}, {53, 7.8231}, {54, 7.8488}, {55, 7.9871}, {56, 8}, {57, 8},
        {58, 8}, {59, 8}, {60, 8}, {61, 8}, {62, 8}, {63, 8}, {65, 8.5987}, {66, 8.6213}, {67, 8 + 1 / r2},
        {68, 8.7731}, {69, 8.8287}, {70, 8.9121}, {71, 8.9633}, {72, 9}, {73, 9}, {74, 9}, {75, 9}, {76, 9},
        {77, 9}, {78, 9}, {79, 9}, {80, 9}, {82, 9.5987}, {83, 9.6815}, {84, 9 + 1 / r2}, {85, 9.7471},
        {86, 9.8441}, {87, 9.9018}, {88, 9.9512}, {89, 9.9871}, {90, 10}, {91, 10}, {92, 10}, {93, 10},
        {94, 10}, {95, 10}, {96, 10}, {97, 10}, {98, 10}, {99, 10}};
    if (n > 100) return 2 * tableS((n + 3) / 4);
    long long r = (long long)llround(std::sqrt((double)n));
    if (r * r == n) return (double)r;
    auto it = T.find((int)n);
    return it == T.end() ? std::ceil(std::sqrt((double)n)) : it->second;
}

struct Sq { double x, y, c, s; };

int main(int argc, char **argv) {
    if (argc < 3) finish(0, "usage: check in out [ref]");
    long long n;
    {
        TokReader in(argv[1]);
        if (!in.readInt(n, 1, 10000000)) finish(0, "bad input file");
    }
    long long rt = (long long)llround(std::sqrt((double)n));
    bool isSquare = (rt * rt == n);
    double sref = -1;
    if (argc >= 4) {
        TokReader rf(argv[3]);
        double v;
        if (rf.ok() && rf.readDouble(v) && v > 0) sref = v;
    }
    if (sref <= 0) sref = tableS(n);

    const double EPS = 1e-7;
    TokReader out(argv[2]);
    double L;
    if (!out.readDouble(L)) finish(0, "invalid: first token must be a finite real L");
    vector<Sq> q((size_t)n);
    const double PI = std::acos(-1.0);
    for (long long i = 0; i < n; i++) {
        double x, y, a;
        if (!out.readDouble(x) || !out.readDouble(y) || !out.readDouble(a))
            finish(0, "invalid: expected n lines 'x y a' of finite reals");
        if (!(a >= 0.0 && a < 180.0)) finish(0, "invalid: angle outside [0,180)");
        double t = a * PI / 180.0;
        q[i] = {x, y, std::cos(t), std::sin(t)};
    }
    if (!out.atEOF()) finish(0, "invalid: extra tokens after the n squares");
    if (!(L > 0)) finish(0, "invalid: L must be positive");
    // containment: the square's extent along x and y is h = (|cos|+|sin|)/2 around the centre
    for (long long i = 0; i < n; i++) {
        double h = 0.5 * (std::fabs(q[i].c) + std::fabs(q[i].s));
        double viol = max(max(h - q[i].x, q[i].x + h - L), max(h - q[i].y, q[i].y + h - L));
        if (viol > EPS) {
            char b[160];
            snprintf(b, sizeof b, "invalid: square %lld sticks out of the container by %.3g", i + 1, viol);
            finish(0, b);
        }
    }
    if (L > 1e15) finish(0, "valid-looking but L > 1e15: score rounds to 0");
    // neighbour search on a grid of 1.5 x 1.5 cells (interacting centres are closer than sqrt(2))
    const double CELL = 1.5;
    vector<tuple<long long, long long, int>> cells((size_t)n);
    for (long long i = 0; i < n; i++)
        cells[i] = make_tuple((long long)std::floor(q[i].x / CELL), (long long)std::floor(q[i].y / CELL), (int)i);
    sort(cells.begin(), cells.end());
    // a valid packing has centre distances >= 1-1e-7 (inscribed disks), so a cell holds at most 7 centres
    for (size_t i = 0; i < cells.size();) {
        size_t j = i;
        while (j < cells.size() && get<0>(cells[j]) == get<0>(cells[i]) && get<1>(cells[j]) == get<1>(cells[i])) j++;
        if (j - i > 16) finish(0, "invalid: too many squares overlap in one region");
        i = j;
    }
    auto proj = [](const Sq &s, double ux, double uy) {
        return 0.5 * (std::fabs(s.c * ux + s.s * uy) + std::fabs(-s.s * ux + s.c * uy));
    };
    auto separation = [&](const Sq &A, const Sq &B) {  // max over the 4 edge normals of the projected gap
        double dx = B.x - A.x, dy = B.y - A.y;
        double axes[4][2] = {{A.c, A.s}, {-A.s, A.c}, {B.c, B.s}, {-B.s, B.c}};
        double best = -1e300;
        for (auto &ax : axes) {
            double g = std::fabs(dx * ax[0] + dy * ax[1]) - proj(A, ax[0], ax[1]) - proj(B, ax[0], ax[1]);
            best = max(best, g);
        }
        return best;
    };
    for (size_t k = 0; k < cells.size(); k++) {
        long long cx = get<0>(cells[k]), cy = get<1>(cells[k]);
        int i = get<2>(cells[k]);
        for (long long ddx = -1; ddx <= 1; ddx++)
            for (long long ddy = -1; ddy <= 1; ddy++) {
                auto lo = lower_bound(cells.begin(), cells.end(), make_tuple(cx + ddx, cy + ddy, INT_MIN));
                for (auto it = lo; it != cells.end() && get<0>(*it) == cx + ddx && get<1>(*it) == cy + ddy; ++it) {
                    int j = get<2>(*it);
                    if (j <= i) continue;
                    double dx = q[j].x - q[i].x, dy = q[j].y - q[i].y;
                    if (dx * dx + dy * dy >= 2.0 + 1e-6) continue;  // circumscribed circles apart
                    double sep = separation(q[i], q[j]);
                    if (sep < -EPS) {
                        char b[200];
                        snprintf(b, sizeof b, "invalid: squares %d and %d overlap (depth %.3g)", i + 1, j + 1, -sep);
                        finish(0, b);
                    }
                }
            }
    }
    double P;
    char b[200];
    if (isSquare) {
        P = (L <= std::sqrt((double)n) + 1e-12) ? 100.0 : 0.0;
        snprintf(b, sizeof b, "OK (square n) L=%.12f target sqrt(n)=%lld", L, rt);
    } else {
        double Lx = 60.0 * sref / L;
        P = (Lx <= 60.0) ? Lx : min(100.0, 60.0 + log(sref / L));
        snprintf(b, sizeof b, "OK L=%.12f s(n)=%.12f", L, sref);
    }
    finish(P, b);
}
