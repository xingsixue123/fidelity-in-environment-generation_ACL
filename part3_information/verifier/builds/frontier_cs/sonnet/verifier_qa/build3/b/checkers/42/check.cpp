// Problem 42 - pack n unit squares into an L x L container.
// ref file: s(n) (decimal string) for non-square n; unused for square n.
#include "common.h"
#include "table.h"

struct Sq { double x, y, c, s; };

static bool overlapping(const Sq& A, const Sq& B) {
    double dx = B.x - A.x, dy = B.y - A.y;
    if (dx * dx + dy * dy > 2.0 + 1e-6) return false;     // circumscribed circles are disjoint
    const double ax[4][2] = {{A.c, A.s}, {-A.s, A.c}, {B.c, B.s}, {-B.s, B.c}};
    for (int k = 0; k < 4; k++) {
        double a0 = ax[k][0], a1 = ax[k][1];
        double hA = 0.5 * (fabs(A.c * a0 + A.s * a1) + fabs(-A.s * a0 + A.c * a1));
        double hB = 0.5 * (fabs(B.c * a0 + B.s * a1) + fabs(-B.s * a0 + B.c * a1));
        double pen = hA + hB - fabs(dx * a0 + dy * a1);    // overlap of the projected intervals on this axis
        if (pen <= 1e-7) return false;                      // separated (up to the tolerance) on some axis
    }
    return true;
}

int main(int argc, char** argv) {
    if (argc < 3) { printf("usage\n"); print_points(0); return 0; }
    vector<ll> in;
    if (!readInputInts(argv[1], in) || in.empty()) finishMsg(0, "bad input file");
    ll n = in[0];
    if (n < 1) finishMsg(0, "bad input");
    ll r0 = (ll)sqrtl((ld)n);
    while (r0 * r0 > n) r0--;
    while ((r0 + 1) * (r0 + 1) <= n) r0++;
    bool square = (r0 * r0 == n);

    double sref = -1;
    if (!square) {
        for (auto& c : refCandidates(argv[1], argc > 3 ? argv[3] : nullptr, TABLE, sizeof(TABLE) / sizeof(TABLE[0]))) {
            double v;
            if (!c.empty() && parseDoubleStrict(c[0], v) && v >= r0 && v < 1e7) { sref = v; break; }
        }
        if (sref < 0) finishMsg(0, "no usable reference value");
    }

    TokenReader tr(argv[2]);
    if (!tr.ok()) INVALID("cannot open output");
    double L;
    int s = readReal(tr, L);
    if (s != RD_OK) INVALID("L: %s", rname(s));
    if (!(L > 0)) INVALID("L must be positive");
    if (L > 1e12) finishMsg(0, "invalid: L larger than 1e12 cannot be verified");

    const double EPS = 1e-7;
    vector<Sq> sq(n);
    for (ll i = 0; i < n; i++) {
        double x, y, a;
        if ((s = readReal(tr, x)) != RD_OK) INVALID("square %lld x: %s", i + 1, rname(s));
        if ((s = readReal(tr, y)) != RD_OK) INVALID("square %lld y: %s", i + 1, rname(s));
        if ((s = readReal(tr, a)) != RD_OK) INVALID("square %lld angle: %s", i + 1, rname(s));
        if (!(a >= 0.0 && a < 180.0)) INVALID("square %lld angle outside [0,180)", i + 1);
        double th = (double)((ld)a * 3.14159265358979323846264338327950288L / 180.0L);
        double c = cos(th), sn = sin(th);
        double h = 0.5 * (fabs(c) + fabs(sn));
        if (x - h < -EPS || x + h > L + EPS || y - h < -EPS || y + h > L + EPS) INVALID("square %lld sticks out of the container", i + 1);
        sq[i] = {x, y, c, sn};
    }
    if (!tr.onlyWsLeft()) INVALID("extra content after the n squares");

    // spatial grid: cell side 1.5 > sqrt(2) (+tolerance); candidates are in the 3x3 neighbourhood
    const double CS = 1.5;
    struct Key { ll cx, cy; int id; };
    vector<Key> keys(n);
    for (ll i = 0; i < n; i++) keys[i] = {(ll)floor(sq[i].x / CS), (ll)floor(sq[i].y / CS), (int)i};
    auto lessK = [](const Key& a, const Key& b) { return a.cx != b.cx ? a.cx < b.cx : (a.cy != b.cy ? a.cy < b.cy : a.id < b.id); };
    sort(keys.begin(), keys.end(), lessK);
    for (ll i = 0; i < n; i++) {
        const Key& k = keys[i];
        for (ll dx = -1; dx <= 1; dx++)
            for (ll dy = -1; dy <= 1; dy++) {
                Key probe{k.cx + dx, k.cy + dy, -1};
                auto it = lower_bound(keys.begin(), keys.end(), probe, lessK);
                for (; it != keys.end() && it->cx == probe.cx && it->cy == probe.cy; ++it) {
                    if (it->id <= k.id) continue;
                    if (overlapping(sq[k.id], sq[it->id])) INVALID("squares %d and %d overlap", k.id + 1, it->id + 1);
                }
            }
    }

    double P;
    if (square) {
        P = (L <= sqrt((double)n) + 1e-12) ? 100.0 : 0.0;
        finishMsg(P, "valid (square n): L=%.12f sqrt(n)=%.12f", L, sqrt((double)n));
    }
    long double Lx = 60.0L * sref / L;
    if (Lx <= 60.0L) P = (double)Lx;
    else P = (double)min<long double>(100.0L, 60.0L + logl((long double)sref / L));
    finishMsg(P, "valid: L=%.12f s(n)=%.12f", L, sref);
}
