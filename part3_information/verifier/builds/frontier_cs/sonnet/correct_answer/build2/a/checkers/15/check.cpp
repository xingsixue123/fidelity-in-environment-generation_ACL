// Checker for problem 15: lexicographically smallest permutation via prefix/suffix swaps.
// usage: check <input> <output> <reference(unused)>
#include "reader.h"
using namespace std;

static int n;
static vector<int> p;

// lexicographically smallest permutation reachable from p within 4n ops (exhaustive for small n, identity otherwise)
static vector<int> target() {
    vector<int> id(n);
    iota(id.begin(), id.end(), 1);
    if (n >= 9) return id; // identity is always reachable within 4n operations for n >= 9 (constructive solutions exist)
    // BFS over all permutations up to depth 4n
    map<vector<int>, int> dist;
    deque<vector<int>> q;
    dist[p] = 0; q.push_back(p);
    vector<int> best = p;
    while (!q.empty()) {
        vector<int> cur = q.front(); q.pop_front();
        int d = dist[cur];
        if (cur < best) best = cur;
        if (d == 4 * n) continue;
        for (int x = 1; x < n; x++) for (int y = 1; x + y < n; y++) {
            vector<int> nx;
            nx.reserve(n);
            nx.insert(nx.end(), cur.end() - y, cur.end());
            nx.insert(nx.end(), cur.begin() + x, cur.end() - y);
            nx.insert(nx.end(), cur.begin(), cur.begin() + x);
            if (!dist.count(nx)) { dist[nx] = d + 1; q.push_back(nx); }
        }
    }
    return best;
}

static double pointsFor(double x) {
    double a = 2.0 * n + 1;
    if (x == 0) return 100;
    double L = 60.0 * max(0.0, (4.0 * n - x) / (2.0 * n - 1));
    if (L <= 60) return L;
    return min(100.0, 60 + log(a / x));
}

int main(int argc, char** argv) {
    if (argc < 3) { emit_points(0); return 0; }
    try {
        Reader in(argv[1]);
        long long nn;
        if (!in.readInt(nn) || nn < 3) { puts("bad input"); emit_points(0); return 0; }
        n = (int)nn;
        p.resize(n);
        for (int i = 0; i < n; i++) { long long v; if (!in.readInt(v)) { puts("bad input"); emit_points(0); return 0; } p[i] = (int)v; }
        Reader out(argv[2], 1 << 27);
        if (!out.opened()) { puts("cannot open output"); emit_points(0); return 0; }
        long long m;
        if (!out.readInt(m)) { puts("missing operation count"); emit_points(0); return 0; }
        if (m < 0 || m > 4LL * n) { puts("operation count out of range"); emit_points(0); return 0; }
        vector<int> cur = p, tmp(n);
        for (long long i = 0; i < m; i++) {
            long long x, y;
            if (!out.readInt(x) || !out.readInt(y)) { puts("truncated output"); emit_points(0); return 0; }
            if (x <= 0 || y <= 0 || x + y >= n) { printf("bad operation %lld: %lld %lld\n", i + 1, x, y); emit_points(0); return 0; }
            int k = 0;
            for (int j = n - (int)y; j < n; j++) tmp[k++] = cur[j];
            for (int j = (int)x; j < n - (int)y; j++) tmp[k++] = cur[j];
            for (int j = 0; j < (int)x; j++) tmp[k++] = cur[j];
            cur.swap(tmp);
        }
        if (!out.atEOF()) { puts("trailing garbage"); emit_points(0); return 0; }
        if (out.overflow) { puts("output too large"); emit_points(0); return 0; }
        vector<int> tg = target();
        if (cur != tg) { puts("final permutation is not the lexicographically smallest reachable one"); emit_points(0); return 0; }
        printf("ops=%lld n=%d\n", m, n);
        emit_points(pointsFor((double)m));
    } catch (...) {
        emit_points(0);
    }
    return 0;
}
