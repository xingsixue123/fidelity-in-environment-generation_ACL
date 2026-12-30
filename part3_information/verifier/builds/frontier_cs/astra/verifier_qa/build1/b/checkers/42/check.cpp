#include "common.hpp"
using namespace grading;
struct Square { long double x, y, ux, uy; };
static bool disjoint(const Square &a, const Square &b) {
    long double dx = b.x - a.x, dy = b.y - a.y;
    for (auto [nx, ny] : {pair{a.ux,a.uy}, pair{-a.uy,a.ux},
                         pair{b.ux,b.uy}, pair{-b.uy,b.ux}}) {
        long double ra = 0.5L * (fabsl(nx*a.ux+ny*a.uy) + fabsl(-nx*a.uy+ny*a.ux));
        long double rb = 0.5L * (fabsl(nx*b.ux+ny*b.uy) + fabsl(-nx*b.uy+ny*b.ux));
        if (ra + rb - fabsl(dx*nx+dy*ny) <= 1e-7L) return true;
    }
    return false;
}
int main(int argc, char **argv) { return run(argc, argv, [](char **a) -> long double {
    Reader in(a[1]), out(a[2]);
    int n = in.integer(1, 100000);
    long double L = out.real(); require(L > 0);
    vector<Square> s(n);
    for (auto &v : s) {
        v.x = out.real(); v.y = out.real();
        double angle = out.real(); require(angle >= 0 && angle < 180);
        long double t = angle * acosl(-1.L) / 180;
        v.ux = cosl(t); v.uy = sinl(t);
        long double h = (fabsl(v.ux) + fabsl(v.uy)) / 2;
        require(v.x >= h - 1e-7L && v.y >= h - 1e-7L &&
                L - v.x >= h - 1e-7L && L - v.y >= h - 1e-7L);
    }
    out.end();
    // Sweep a strip of width 2, querying a height-4 window. A feasible packing
    // has only O(1) centers in this window; infeasible crowding fails promptly.
    sort(s.begin(), s.end(), [](auto &u, auto &v) { return u.x < v.x; });
    multimap<long double,int> active;
    vector<multimap<long double,int>::iterator> locations(n);
    int left = 0;
    for (int i = 0; i < n; ++i) {
        while (left < i && s[i].x - s[left].x > 2) active.erase(locations[left++]);
        auto end = active.upper_bound(s[i].y + 2);
        for (auto it = active.lower_bound(s[i].y - 2); it != end; ++it)
            require(disjoint(s[i], s[it->second]));
        locations[i] = active.emplace(s[i].y, i);
    }
    int root = sqrt(n);
    if (root * root == n) return L <= root + 1e-12L ? 100 : 0;
    Reader ref(a[3]); long double target = ref.real(); ref.end();
    return minScore(L, target);
}); }
