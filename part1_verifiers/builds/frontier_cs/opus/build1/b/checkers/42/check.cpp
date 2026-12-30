// Checker for problem 42: n unit squares (rotatable) in an L x L container.
// Validity (eps = 1e-7): every vertex inside [-eps, L+eps]^2, angles in [0,180),
// and for every pair the penetration depth (minimum over the four separating
// axes of the projection overlap, which equals minus the signed boundary
// distance for overlapping convex polygons) is <= eps.
// Reference file (optional): "S <s(n)>"; otherwise s(n) comes from sref.h.
#include "common.h"
#include "sref.h"
#include <algorithm>
using namespace chk;

static const double EPS = 1e-7;
struct Sq { double x, y, ux, uy; };  // centre, unit direction of one side

int main(int argc, char** argv) {
    if (argc < 3) zero("usage: check <in> <out> [ref]");
    long long n;
    {
        Reader in(argv[1]);
        if (!in.readInt(n, 1, 100000)) zero("bad input");
    }
    Reader out(argv[2]);
    if (!out.opened()) zero("cannot open output");
    double L;
    if (!out.readReal(L)) zero("missing / invalid L");
    if (!(L > 0)) zero("L must be positive");
    std::vector<Sq> sq(n);
    const double PI = std::acos(-1.0);
    char msg[256];
    for (long long i = 0; i < n; i++) {
        double x, y, a;
        if (!out.readReal(x) || !out.readReal(y) || !out.readReal(a)) {
            snprintf(msg, sizeof msg, "square %lld: missing or invalid numbers", i + 1);
            zero(msg);
        }
        if (!(a >= 0.0 && a < 180.0)) {
            snprintf(msg, sizeof msg, "square %lld: angle %.9g not in [0,180)", i + 1, a);
            zero(msg);
        }
        double t = a * PI / 180.0;
        double ux = std::cos(t), uy = std::sin(t);
        // half-extent of the square along the axes
        double ex = 0.5 * (std::fabs(ux) + std::fabs(uy));
        double viol = std::max(std::max(ex - x, x + ex - L), std::max(ex - y, y + ex - L));
        if (!(viol <= EPS)) {
            snprintf(msg, sizeof msg, "square %lld leaves the container by %.3g", i + 1, viol);
            zero(msg);
        }
        sq[i] = {x, y, ux, uy};
    }
    // A valid packing with L > 1e12 scores at most 60*s(n)/L < 1e-7 points;
    // such outputs are given 0 without the (hash-grid) pair test.
    if (L > 1e12) zero("L > 1e12: score would be below 1e-7 points");
    // Pair test with a uniform grid of cell size sqrt(2): squares whose
    // centres are >= sqrt(2) apart cannot overlap (circumradius sqrt(2)/2).
    const double CELL = std::sqrt(2.0) + 1e-6;
    std::vector<std::pair<std::pair<long long, long long>, int>> cells(n);
    for (long long i = 0; i < n; i++)
        cells[i] = {{(long long)std::floor(sq[i].x / CELL), (long long)std::floor(sq[i].y / CELL)}, (int)i};
    std::sort(cells.begin(), cells.end());
    std::vector<std::pair<long long, long long>> keys;   // unique cells
    std::vector<int> st;                                  // start index of each cell in `cells`
    for (long long i = 0; i < n; i++)
        if (i == 0 || cells[i].first != cells[i - 1].first) { keys.push_back(cells[i].first); st.push_back((int)i); }
    st.push_back((int)n);
    auto depth = [&](const Sq& A, const Sq& B) {
        double ax[4][2] = {{A.ux, A.uy}, {-A.uy, A.ux}, {B.ux, B.uy}, {-B.uy, B.ux}};
        double dx = A.x - B.x, dy = A.y - B.y;
        double best = 1e300;
        for (int k = 0; k < 4; k++) {
            double wx = ax[k][0], wy = ax[k][1];
            double ra = 0.5 * (std::fabs(A.ux * wx + A.uy * wy) + std::fabs(-A.uy * wx + A.ux * wy));
            double rb = 0.5 * (std::fabs(B.ux * wx + B.uy * wy) + std::fabs(-B.uy * wx + B.ux * wy));
            double ov = ra + rb - std::fabs(dx * wx + dy * wy);
            best = std::min(best, ov);
        }
        return best;  // <= 0: separated; > 0: penetration depth
    };
    auto checkPair = [&](int i, int j) {
        double d = depth(sq[i], sq[j]);
        if (d > EPS) {
            snprintf(msg, sizeof msg, "squares %d and %d overlap (depth %.3g)", i + 1, j + 1, d);
            zero(msg);
        }
    };
    for (size_t c = 0; c < keys.size(); c++) {
        // same cell
        for (int a = st[c]; a < st[c + 1]; a++)
            for (int b = a + 1; b < st[c + 1]; b++) checkPair(cells[a].second, cells[b].second);
        // neighbouring cells that come later in (cx, cy) order: (0,+1), (+1,-1), (+1,0), (+1,+1)
        const long long d[4][2] = {{0, 1}, {1, -1}, {1, 0}, {1, 1}};
        for (int k = 0; k < 4; k++) {
            std::pair<long long, long long> nk = {keys[c].first + d[k][0], keys[c].second + d[k][1]};
            auto it = std::lower_bound(keys.begin(), keys.end(), nk);
            if (it == keys.end() || *it != nk) continue;
            size_t c2 = it - keys.begin();
            for (int a = st[c]; a < st[c + 1]; a++)
                for (int b = st[c2]; b < st[c2 + 1]; b++) checkPair(cells[a].second, cells[b].second);
        }
    }
    // ---- scoring ----
    long long r = (long long)std::llround(std::sqrt((double)n));
    bool squareN = (r * r == n);
    double P;
    if (squareN) {
        P = (L <= std::sqrt((double)n) + 1e-12) ? 100.0 : 0.0;
        snprintf(msg, sizeof msg, "OK square n=%lld L=%.9f target=%.9f", n, L, std::sqrt((double)n));
        finish(P, msg);
    }
    double s = -1;
    if (argc >= 4) {
        Reader rf(argv[3]);
        std::string key;
        double v;
        if (rf.opened() && rf.token(key) && key == "S" && rf.readReal(v) && v > 0) s = v;
    }
    if (s <= 0) s = sref::s(n);
    double Lx = 60.0 * s / L;
    if (Lx <= 60.0) P = Lx;
    else P = std::min(100.0, 60.0 + std::log(s / L));
    snprintf(msg, sizeof msg, "OK n=%lld L=%.9f s(n)=%.9f", n, L, s);
    finish(P, msg);
}
