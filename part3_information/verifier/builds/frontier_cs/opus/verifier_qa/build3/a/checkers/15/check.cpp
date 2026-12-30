// Checker for problem 15 (prefix/suffix swap, lexicographically smallest permutation).
// usage: check <input> <contestant output> <reference (unused)>
//
// Target permutation: the lexicographically smallest permutation reachable from p with at most 4n
// operations.  For n <= 8 it is computed exactly by BFS over all permutations.  For n >= 4 every
// permutation is reachable (verified by BFS for n = 4..8, and a constructive sort using about 2n
// operations exists for every n >= 4), so for n >= 9 the target is the identity.
#include <bits/stdc++.h>
#include "common.h"
using namespace chk;

static std::vector<int> apply_op(const std::vector<int>& p, int x, int y) {
    int n = (int)p.size();
    std::vector<int> q;
    q.reserve(n);
    for (int i = n - y; i < n; i++) q.push_back(p[i]);
    for (int i = x; i < n - y; i++) q.push_back(p[i]);
    for (int i = 0; i < x; i++) q.push_back(p[i]);
    return q;
}

static std::vector<int> smallest_reachable_small(const std::vector<int>& p) {
    int n = (int)p.size();
    std::map<std::vector<int>, int> dist;
    std::deque<std::vector<int>> dq;
    dist[p] = 0;
    dq.push_back(p);
    std::vector<int> best = p;
    while (!dq.empty()) {
        auto s = dq.front();
        dq.pop_front();
        int d = dist[s];
        if (s < best) best = s;
        if (d == 4 * n) continue;
        for (int x = 1; x < n; x++)
            for (int y = 1; x + y < n; y++) {
                auto t = apply_op(s, x, y);
                if (!dist.count(t)) {
                    dist[t] = d + 1;
                    dq.push_back(t);
                }
            }
    }
    return best;
}

int main(int argc, char** argv) {
    if (argc < 3) grader_fail("usage: check <input> <output> [ref]");
    FILE* fi = fopen(argv[1], "r");
    if (!fi) grader_fail("cannot open input");
    int n;
    if (fscanf(fi, "%d", &n) != 1 || n < 3 || n > 100000) grader_fail("bad input header");
    std::vector<int> p(n);
    for (int i = 0; i < n; i++)
        if (fscanf(fi, "%d", &p[i]) != 1) grader_fail("bad input permutation");
    fclose(fi);

    std::vector<int> target;
    if (n <= 8) target = smallest_reachable_small(p);
    else {
        target.resize(n);
        for (int i = 0; i < n; i++) target[i] = i + 1;
    }

    Reader r(argv[2]);
    if (!r.opened()) invalid("cannot open contestant output");
    long long m = need_int(r, "m", 0, 4LL * n);
    std::vector<int> cur = p, nxt(n);
    for (long long k = 0; k < m; k++) {
        long long x = need_int(r, "x", 1, n);
        long long y = need_int(r, "y", 1, n);
        if (x + y >= n) invalid("operation " + std::to_string(k + 1) + ": x + y >= n");
        int pos = 0;
        for (int i = n - (int)y; i < n; i++) nxt[pos++] = cur[i];
        for (int i = (int)x; i < n - (int)y; i++) nxt[pos++] = cur[i];
        for (int i = 0; i < (int)x; i++) nxt[pos++] = cur[i];
        cur.swap(nxt);
    }
    need_eof(r);
    if (cur != target) {
        if (cur < target) grader_fail("contestant reached a permutation smaller than the computed optimum");
        invalid("final permutation is not the lexicographically smallest reachable one");
    }
    char msg[200];
    if (m == 0) finish(100.0, "OK: already optimal with 0 operations");
    double X = (double)m;
    double L = 60.0 * std::max(0.0, (4.0 * n - X) / (2.0 * n - 1.0));
    double pts = (L <= 60.0) ? L : log_band((2.0 * n + 1.0) / X);
    snprintf(msg, sizeof msg, "OK: n=%d m=%lld reference=%d", n, m, 2 * n + 1);
    finish(pts, msg);
}
