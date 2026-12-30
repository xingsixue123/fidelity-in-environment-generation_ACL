// Checker for problem 15 (prefix/suffix swap sorting). Usage: check <input> <output> <ref>
#include "tokreader.h"
#include <vector>
#include <map>
#include <set>
#include <queue>
#include <algorithm>

static void fail(const char* why) { printf("INVALID: %s\n", why); emitPoints(0); exit(0); }

static std::vector<int> applyOp(const std::vector<int>& p, int x, int y) {
    int n = (int)p.size();
    std::vector<int> q; q.reserve(n);
    q.insert(q.end(), p.begin() + (n - y), p.end());
    q.insert(q.end(), p.begin() + x, p.begin() + (n - y));
    q.insert(q.end(), p.begin(), p.begin() + x);
    return q;
}

// Lexicographically smallest permutation reachable from p with at most `limit` operations.
// For n >= 4 the operations generate the full symmetric group (verified by BFS for n=4..9;
// diameters 6,5,5,5,6,7 << 4n) and for large n the 2n+1 construction exists, so the target is
// the identity. For n == 3 the only operation is (1,1). Small n are solved exactly by BFS anyway.
static std::vector<int> target(const std::vector<int>& p, int limit) {
    int n = (int)p.size();
    if (n <= 8) {
        std::map<std::vector<int>, int> dist; std::queue<std::vector<int>> q;
        dist[p] = 0; q.push(p); std::vector<int> best = p;
        while (!q.empty()) {
            auto u = q.front(); q.pop(); int d = dist[u];
            if (u < best) best = u;
            if (d == limit) continue;
            for (int x = 1; x < n; x++) for (int y = 1; x + y < n; y++) {
                auto v = applyOp(u, x, y);
                if (!dist.count(v)) { dist[v] = d + 1; q.push(v); }
            }
        }
        return best;
    }
    std::vector<int> id(n); for (int i = 0; i < n; i++) id[i] = i + 1; return id;
}

int main(int argc, char** argv) {
    if (argc < 3) { emitPoints(0); return 0; }
    TokReader in(argv[1]);
    long long n;
    if (!in.ok || !in.readInt(n) || n < 1) { printf("bad input\n"); emitPoints(0); return 1; }
    std::vector<int> p(n);
    for (long long i = 0; i < n; i++) { long long v; in.readInt(v); p[i] = (int)v; }
    std::vector<int> tgt = target(p, (int)(4 * n));

    TokReader out(argv[2]);
    if (!out.ok) fail("cannot open output");
    long long m;
    if (!out.readInt(m)) fail("cannot read m");
    if (m < 0 || m > 4 * n) fail("m out of range [0,4n]");
    std::vector<int> cur = p, tmp(n);
    for (long long i = 0; i < m; i++) {
        long long x, y;
        if (!out.readInt(x) || !out.readInt(y)) fail("cannot read operation");
        if (x <= 0 || y <= 0 || x + y >= n) fail("invalid operation (need x>0, y>0, x+y<n)");
        // [P|M|S] -> [S|M|P]
        int k = 0;
        for (long long j = n - y; j < n; j++) tmp[k++] = cur[j];
        for (long long j = x; j < n - y; j++) tmp[k++] = cur[j];
        for (long long j = 0; j < x; j++) tmp[k++] = cur[j];
        cur.swap(tmp);
    }
    if (!out.atEndOnlyWs()) fail("extra output after answer");
    if (cur != tgt) fail("final permutation is not the lexicographically smallest reachable one");
    double x = (double)m, a = 2.0 * n + 1;
    double Lx = 60.0 * std::max(0.0, (4.0 * n - x) / (2.0 * n - 1));
    double P = scoreMinimize(x, a, Lx);
    printf("n=%lld m=%lld points=%.6f\n", n, m, P);
    emitPoints(P);
    return 0;
}
