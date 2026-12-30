// Checker for problem 15 (prefix/suffix swap, lexicographically smallest then fewest operations).
#include "common.h"
#include <map>
#include <deque>
#include <algorithm>
using namespace chk;

static std::vector<int> applyOp(const std::vector<int>& p, int x, int y) {
    int n = (int)p.size();
    std::vector<int> q;
    q.reserve(n);
    q.insert(q.end(), p.begin() + (n - y), p.end());
    q.insert(q.end(), p.begin() + x, p.begin() + (n - y));
    q.insert(q.end(), p.begin(), p.begin() + x);
    return q;
}

// Lexicographically smallest permutation reachable from p with at most 4n operations.
// For n <= 8 this is computed exactly by BFS; for n >= 4 every permutation can be sorted
// in far fewer than 4n operations (verified exhaustively for n = 4..9, and constructively
// for the official n = 1000 inputs), so the identity is the target.
static std::vector<int> target(const std::vector<int>& p) {
    int n = (int)p.size();
    if (n > 8) {
        std::vector<int> id(n);
        for (int i = 0; i < n; ++i) id[i] = i + 1;
        return id;
    }
    std::map<std::vector<int>, int> dist;
    std::deque<std::vector<int>> dq;
    dist[p] = 0;
    dq.push_back(p);
    std::vector<int> best = p;
    while (!dq.empty()) {
        std::vector<int> cur = dq.front(); dq.pop_front();
        int d = dist[cur];
        if (cur < best) best = cur;
        if (d == 4 * n) continue;
        for (int x = 1; x < n; ++x)
            for (int y = 1; x + y < n; ++y) {
                std::vector<int> q = applyOp(cur, x, y);
                if (!dist.count(q)) { dist[q] = d + 1; dq.push_back(q); }
            }
    }
    return best;
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <input> <output> [ref]");
    // ---- input (trusted)
    Reader in(argv[1]);
    long long n;
    if (!in.readInt(n, 3, 1000000)) finish(0, "bad input file");
    std::vector<int> p(n);
    for (long long i = 0; i < n; ++i) { long long v; if (!in.readInt(v, 1, n)) finish(0, "bad input file"); p[i] = (int)v; }
    std::vector<int> tgt = target(p);

    // ---- contestant output
    Reader out(argv[2]);
    long long m;
    if (!out.readLL(m)) fail("cannot read the number of operations m");
    if (m < 0 || m > 4 * n) fail("m = " + std::to_string(m) + " is outside [0, 4n]");
    std::vector<int> cur = p, nxt(n);
    for (long long i = 0; i < m; ++i) {
        long long x, y;
        if (!out.readLL(x) || !out.readLL(y)) fail("cannot read operation " + std::to_string(i + 1));
        if (!(x > 0 && y > 0 && x + y < n))
            fail("operation " + std::to_string(i + 1) + " has invalid x=" + std::to_string(x) + " y=" + std::to_string(y));
        // [Prefix | Middle | Suffix] -> [Suffix | Middle | Prefix]
        int k = 0;
        for (long long j = n - y; j < n; ++j) nxt[k++] = cur[j];
        for (long long j = x; j < n - y; ++j) nxt[k++] = cur[j];
        for (long long j = 0; j < x; ++j) nxt[k++] = cur[j];
        cur.swap(nxt);
    }
    if (cur != tgt) fail("final permutation is not the lexicographically smallest reachable one");

    double pts;
    if (m == 0) pts = 100.0;
    else {
        double L = 60.0 * std::max(0.0, (4.0 * n - (double)m) / (2.0 * n - 1.0));
        double r = (2.0 * n + 1.0) / (double)m;
        pts = bandScore(L, r);
    }
    finish(pts, "OK m=" + std::to_string(m) + " n=" + std::to_string(n));
}
