// Problem 15: prefix/suffix swap, reach the lexicographically smallest permutation, score by operation count.
#include "ckcommon.h"
using namespace std;

static vector<int> applyOp(const vector<int>& p, int x, int y) {
    int n = p.size();
    vector<int> r;
    r.reserve(n);
    for (int i = n - y; i < n; i++) r.push_back(p[i]);
    for (int i = x; i < n - y; i++) r.push_back(p[i]);
    for (int i = 0; i < x; i++) r.push_back(p[i]);
    return r;
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    Reader in;
    if (!in.open(argv[1])) finish(0, "cannot open input");
    long long n;
    if (!in.readInt(n) || n < 3 || n > 100000) finish(0, "bad input");
    vector<int> p(n);
    for (auto& v : p) { long long t; if (!in.readInt(t)) finish(0, "bad input"); v = (int)t; }

    // Target = lexicographically smallest permutation reachable with at most 4n operations.
    // For n <= 7 it is computed exactly by BFS; for larger n the identity is always reachable
    // (it is reachable in about 2n operations, see DECISIONS.md).
    int limit = 4 * (int)n;
    vector<int> target(n);
    iota(target.begin(), target.end(), 1);
    if (n <= 7) {
        map<vector<int>, int> dist;
        queue<vector<int>> q;
        dist[p] = 0; q.push(p);
        vector<int> best = p;
        while (!q.empty()) {
            auto cur = q.front(); q.pop();
            int d = dist[cur];
            if (cur < best) best = cur;
            if (d == limit) continue;
            for (int x = 1; x < n; x++) for (int y = 1; x + y < n; y++) {
                auto nx = applyOp(cur, x, y);
                if (!dist.count(nx)) { dist[nx] = d + 1; q.push(nx); }
            }
        }
        target = best;
    }

    Reader out;
    if (!out.open(argv[2], 64ULL << 20)) finish(0, "cannot open output");
    long long m;
    if (!out.readInt(m)) finish(0, "no operation count");
    if (m < 0 || m > limit) finish(0, "operation count out of range");
    vector<int> cur = p, tmp(n);
    for (long long i = 0; i < m; i++) {
        long long x, y;
        if (!out.readInt(x) || !out.readInt(y)) finish(0, "missing operation");
        if (x <= 0 || y <= 0 || x + y >= n) finish(0, "invalid operation parameters");
        // [prefix x | middle | suffix y] -> [suffix | middle | prefix]
        int k = 0;
        for (long long j = n - y; j < n; j++) tmp[k++] = cur[j];
        for (long long j = x; j < n - y; j++) tmp[k++] = cur[j];
        for (long long j = 0; j < x; j++) tmp[k++] = cur[j];
        cur.swap(tmp);
    }
    if (cur != target) finish(0, "final permutation is not the lexicographically smallest reachable one");
    double P;
    if (m == 0) P = 100;
    else {
        double x = (double)m, N = (double)n;
        double L = 60.0 * max(0.0, (4.0 * N - x) / (2.0 * N - 1.0));
        P = logBand(L, (2.0 * N + 1.0) / x);
    }
    char b[128]; snprintf(b, sizeof b, "ok: m=%lld", m);
    finish(P, b);
}
