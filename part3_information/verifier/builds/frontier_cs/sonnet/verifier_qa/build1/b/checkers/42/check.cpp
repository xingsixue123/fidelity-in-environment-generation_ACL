// Problem 42: pack n unit squares (arbitrary rotation) into an L x L container, minimise L.
#include "common.h"
using namespace std;

static const double EPS = 1e-7;

// recorded comparison side lengths s(m) (values supplied by the environment owner)
static const std::map<long long, double> S_TABLE = {
    {5, 2.7072}, {10, 3.7071067811865475}, {17, 4.6756}, {19, 4.885618083164127}, {26, 5.621320343559643},
    {28, 5.82842712474619}, {29, 5.9344}, {44, 7.0}, {55, 7.9871}, {66, 8.65685424949238},
    {67, 8.707106781186548}, {68, 8.822875655532295}, {74, 9.0}, {85, 9.742640687119286}, {89, 9.949747468305834}};

// s(n) = recorded value, or 2*s(ceil(n/4)) repeatedly; <0 if undefined
static double sOf(long long n) {
    double mult = 1;
    while (!S_TABLE.count(n)) {
        if (n <= 100) return -1;
        n = (n + 3) / 4;
        mult *= 2;
    }
    return S_TABLE.at(n) * mult;
}
static long long isqrtFloor(long long n) {
    long long r = (long long)sqrtl((long double)n);
    while (r * r > n) r--;
    while ((r + 1) * (r + 1) <= n) r++;
    return r;
}

struct Sq { double x, y, c, s, h; };

// true iff the two squares overlap by more than EPS on every separating-axis candidate
static bool overlapping(const Sq& A, const Sq& B) {
    double dx = B.x - A.x, dy = B.y - A.y;
    // axes of A then of B; half extent of the other square along an axis a: 0.5*(|a.u|+|a.v|)
    const Sq* sq[2] = {&A, &B};
    for (int w = 0; w < 2; w++) {
        const Sq& P = *sq[w];        // owner of the axes
        const Sq& Q = *sq[1 - w];
        for (int k = 0; k < 2; k++) {
            double ax = k == 0 ? P.c : -P.s;
            double ay = k == 0 ? P.s : P.c;
            double centre = fabs(dx * ax + dy * ay);
            double hp = 0.5;
            double hq = 0.5 * (fabs(ax * Q.c + ay * Q.s) + fabs(-ax * Q.s + ay * Q.c));
            double ov = hp + hq - centre;
            if (ov <= EPS) return false;
        }
    }
    return true;
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    FileTokens in;
    long long n;
    if (!in.load(argv[1]) || !in.ll(n) || n < 1 || n > 10000000) finish(0, "bad input file");
    // reference
    long long rt = isqrtFloor(n);
    bool square = (rt * rt == n);
    double sref = -1;
    if (!square) {
        if (argc >= 4) {
            FileTokens ref;
            double v;
            if (ref.load(argv[3]) && ref.dbl(v) && v > 0) sref = v;
        }
        if (sref <= 0) sref = sOf(n);
        if (sref <= 0) sref = ceil(sqrt((double)n));      // not reachable on the official tests
    }

    Out out(argv[2]);
    if (!out.f) invalid("cannot open output");
    double L;
    if (!out.nextReal(L)) invalid("bad L");
    if (!(L > 0)) invalid("L must be positive");
    // A claimed side above 1e18 earns < 1e-13 points whether or not the packing is valid (printed score 0.0000000000);
    // refusing to grid such coordinates keeps the cell indices exact and the work linear.
    if (L > 1e18) finish(0.0, "L > 1e18: score below 1e-13");
    vector<Sq> sq((size_t)n);
    const double DEG = acos(-1.0) / 180.0;
    for (long long i = 0; i < n; i++) {
        double x, y, a;
        if (!out.nextReal(x) || !out.nextReal(y) || !out.nextReal(a)) invalid("missing/malformed square");
        if (!(a >= 0.0 && a < 180.0)) invalid("angle outside [0,180)");
        double th = a * DEG;
        Sq& q = sq[(size_t)i];
        q.x = x; q.y = y; q.c = cos(th); q.s = sin(th);
        q.h = 0.5 * (fabs(q.c) + fabs(q.s));
        if (x - q.h < -EPS || x + q.h > L + EPS || y - q.h < -EPS || y + q.h > L + EPS) invalid("square sticks out of the container");
    }
    if (!out.onlyWhitespaceLeft()) invalid("trailing content after n squares");

    // non-overlap via a hash grid (cell 1.5 > sqrt(2)+eps: only same/adjacent cells can contain overlapping squares)
    struct Item { long long cx, cy; int id; };
    vector<Item> it((size_t)n);
    auto cell = [](double v) -> long long {
        double q = floor(v / 1.5);
        if (q > 7e17) q = 7e17;
        if (q < -7e17) q = -7e17;
        return (long long)q;
    };
    for (long long i = 0; i < n; i++) it[(size_t)i] = {cell(sq[(size_t)i].x), cell(sq[(size_t)i].y), (int)i};
    sort(it.begin(), it.end(), [](const Item& a, const Item& b) { return a.cx != b.cx ? a.cx < b.cx : (a.cy != b.cy ? a.cy < b.cy : a.id < b.id); });
    auto lowerCell = [&](long long cx, long long cy) {
        size_t lo = 0, hi = it.size();
        while (lo < hi) {
            size_t mid = (lo + hi) / 2;
            const Item& m = it[mid];
            if (m.cx < cx || (m.cx == cx && m.cy < cy)) lo = mid + 1; else hi = mid;
        }
        return lo;
    };
    size_t i0 = 0;
    while (i0 < it.size()) {
        size_t i1 = i0;
        while (i1 < it.size() && it[i1].cx == it[i0].cx && it[i1].cy == it[i0].cy) i1++;
        long long cx = it[i0].cx, cy = it[i0].cy;
        for (size_t a = i0; a < i1; a++)
            for (size_t b = a + 1; b < i1; b++)
                if (overlapping(sq[(size_t)it[a].id], sq[(size_t)it[b].id])) invalid("two squares overlap");
        static const int DX[4] = {1, 1, 0, -1}, DY[4] = {0, 1, 1, 1};
        for (int d = 0; d < 4; d++) {
            long long nx = cx + DX[d], ny = cy + DY[d];
            size_t j0 = lowerCell(nx, ny);
            size_t j1 = j0;
            while (j1 < it.size() && it[j1].cx == nx && it[j1].cy == ny) j1++;
            if (j0 == j1) continue;
            for (size_t a = i0; a < i1; a++)
                for (size_t b = j0; b < j1; b++) {
                    const Sq& A = sq[(size_t)it[a].id];
                    const Sq& B = sq[(size_t)it[b].id];
                    double ddx = A.x - B.x, ddy = A.y - B.y;
                    if (ddx * ddx + ddy * ddy > 2.0001 * 1.0 + 1e-5) continue;       // circumcircles (radius sqrt(2)/2) disjoint
                    if (overlapping(A, B)) invalid("two squares overlap");
                }
        }
        i0 = i1;
    }

    double P;
    char msg[200];
    if (square) {
        P = (L <= (double)rt + 1e-12) ? 100.0 : 0.0;
        snprintf(msg, sizeof msg, "valid square n=%lld L=%.12g", n, L);
    } else {
        P = scoreMinInv(L, sref);
        snprintf(msg, sizeof msg, "valid L=%.12g s=%.12g", L, sref);
    }
    finish(P, msg);
}
