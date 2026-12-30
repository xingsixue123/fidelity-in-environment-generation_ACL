// Problem 42: pack n unit squares (any rotation) into a square of side L (minimize L).
#include "common.h"
#include <algorithm>
#include <set>
#include <utility>
using namespace chk;

static const double EPS = 1e-7;

// Recorded comparison side lengths s(m) supplied by the environment owner.
static bool baseS(long long m, double& s) {
    static const std::pair<long long, double> T[] = {
        {5, 2.7072},   {10, 3.7071067811865475}, {17, 4.6756},           {19, 4.885618083164127},
        {26, 5.621320343559643}, {28, 5.82842712474619}, {29, 5.9344},   {44, 7.0},
        {55, 7.9871},  {66, 8.65685424949238},   {67, 8.707106781186548}, {68, 8.822875655532295},
        {74, 9.0},     {85, 9.742640687119286},  {89, 9.949747468305834}};
    for (auto& p : T)
        if (p.first == m) { s = p.second; return true; }
    return false;
}

// s(n) = 2*s(ceil(n/4)) for n > 100, down to a recorded value.
static bool compS(long long n, double& s) {
    double mult = 1.0;
    while (n > 100) { n = (n + 3) / 4; mult *= 2.0; }
    double b;
    if (!baseS(n, b)) return false;
    s = b * mult;
    return true;
}

struct Sq {
    double x, y, c, s;  // centre, cos, sin of the rotation angle
};

int main(int argc, char** argv) {
    if (argc < 3) envError("usage: check <input> <output> [reference]");
    std::vector<std::string> in = readAllTokens(argv[1], 1);
    if (in.empty()) envError("cannot read n");
    long long n = std::atoll(in[0].c_str());
    if (n < 1 || n > 100000) envError("n out of range");
    long long rt = (long long)std::llround(std::sqrt((double)n));
    bool squareN = rt * rt == n;

    double sref = 0;
    if (!squareN) {
        // Prefer the value stored in the reference file; otherwise derive it from the table.
        std::vector<std::string> ref = argc >= 4 ? readAllTokens(argv[3], 1) : std::vector<std::string>();
        bool ok = false;
        if (!ref.empty()) ok = parseRealStrict(ref[0], sref) && sref > 0;
        if (!ok && !compS(n, sref)) envError("no comparison value s(n) for n = " + std::to_string(n));
    }

    TokenReader out;
    out.what = "output";
    out.openOutput(argv[2]);
    double L = readReal(out, "L");
    std::vector<Sq> sq((size_t)n);
    const double DEG = 3.14159265358979323846 / 180.0;
    for (long long i = 0; i < n; i++) {
        std::string id = std::to_string(i + 1);
        double x = readReal(out, "x_" + id), y = readReal(out, "y_" + id), a = readReal(out, "a_" + id);
        if (!(a >= 0.0 && a < 180.0)) reject("square " + id + ": angle " + fmt(a) + " not in [0,180)");
        double th = a * DEG;
        double c = std::cos(th), s = std::sin(th);
        // Containment: the axis-aligned bounding box may exceed [0,L]^2 by at most EPS.
        double h = 0.5 * (std::fabs(c) + std::fabs(s));
        if (x - h < -EPS || y - h < -EPS || x + h > L + EPS || y + h > L + EPS)
            reject("square " + id + " sticks out of the container (centre " + fmt(x) + "," + fmt(y) + ", angle " + fmt(a) + ")");
        sq[(size_t)i] = {x, y, c, s};
    }
    out.expectEnd();

    // Non-overlap via separating axes (two edge normals per square). A pair is accepted if
    // on at least one axis the projections overlap by at most EPS.
    auto separated = [&](const Sq& A, const Sq& B) {
        double dx = B.x - A.x, dy = B.y - A.y;
        const double ax[4][2] = {{A.c, A.s}, {-A.s, A.c}, {B.c, B.s}, {-B.s, B.c}};
        for (int k = 0; k < 4; k++) {
            double ux = ax[k][0], uy = ax[k][1];
            double ra = 0.5 * (std::fabs(ux * A.c + uy * A.s) + std::fabs(-ux * A.s + uy * A.c));
            double rb = 0.5 * (std::fabs(ux * B.c + uy * B.s) + std::fabs(-ux * B.s + uy * B.c));
            double d = std::fabs(dx * ux + dy * uy);
            if (ra + rb - d <= EPS) return true;
        }
        return false;
    };

    // Sweep over x; only centres within 1.5 (> sqrt(2) + EPS) in both coordinates can overlap.
    // Active squares are pairwise non-overlapping (we stop at the first overlap), so each
    // window query returns O(1) candidates.
    const double W = 1.5;
    std::vector<int> ord((size_t)n);
    for (int i = 0; i < (int)n; i++) ord[i] = i;
    std::sort(ord.begin(), ord.end(), [&](int a, int b) { return sq[a].x < sq[b].x; });
    std::set<std::pair<double, int>> active;
    size_t tail = 0;
    for (size_t t = 0; t < ord.size(); t++) {
        const Sq& cur = sq[ord[t]];
        while (tail < t && sq[ord[tail]].x < cur.x - W) {
            active.erase({sq[ord[tail]].y, ord[tail]});
            tail++;
        }
        for (auto it = active.lower_bound({cur.y - W, -1}); it != active.end() && it->first <= cur.y + W; ++it) {
            if (!separated(sq[it->second], cur))
                reject("squares " + std::to_string(it->second + 1) + " and " + std::to_string(ord[t] + 1) + " overlap");
        }
        active.insert({cur.y, ord[t]});
    }

    double P;
    std::string info;
    if (squareN) {
        P = (L <= std::sqrt((double)n) + 1e-12) ? 100.0 : 0.0;
        info = "square n: target sqrt(n) = " + fmt(std::sqrt((double)n));
    } else {
        if (L == 0.0) P = 100.0;  // unreachable for a valid packing, kept for the formula
        else P = logBand(60.0 * sref / L, sref / L);
        info = "s(n) = " + fmt(sref, 17);
    }
    finish(P, "OK: L = " + fmt(L, 15) + ", " + info);
}
