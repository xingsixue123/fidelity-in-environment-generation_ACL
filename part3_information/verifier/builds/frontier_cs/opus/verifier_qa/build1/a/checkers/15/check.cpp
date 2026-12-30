// Checker for problem 15 (prefix/suffix swap to the lexicographically smallest permutation).
// Output: m, then m pairs (x y). Valid iff m <= 4n, every op has x>0, y>0, x+y<n, and the final
// permutation equals the lexicographically smallest permutation reachable within 4n operations
// (identity for n >= 9; exact BFS for n <= 8).
#include "checklib.h"
#include <algorithm>
#include <map>
#include <queue>
using namespace chk;

static std::vector<int> apply_op(const std::vector<int>& p, int x, int y) {
    int n = (int)p.size();
    std::vector<int> q;
    q.reserve(n);
    q.insert(q.end(), p.begin() + (n - y), p.end());
    q.insert(q.end(), p.begin() + x, p.begin() + (n - y));
    q.insert(q.end(), p.begin(), p.begin() + x);
    return q;
}

static std::vector<int> best_target(const std::vector<int>& p) {
    int n = (int)p.size();
    if (n >= 9) {
        std::vector<int> id(n);
        for (int i = 0; i < n; ++i) id[i] = i + 1;
        return id;
    }
    // BFS over reachable permutations within 4n operations.
    std::map<std::vector<int>, int> dist;
    std::queue<std::vector<int>> qu;
    dist[p] = 0;
    qu.push(p);
    std::vector<int> best = p;
    while (!qu.empty()) {
        std::vector<int> cur = qu.front();
        qu.pop();
        int d = dist[cur];
        if (cur < best) best = cur;
        if (d == 4 * n) continue;
        for (int x = 1; x < n; ++x)
            for (int y = 1; x + y < n; ++y) {
                std::vector<int> nx = apply_op(cur, x, y);
                if (!dist.count(nx)) {
                    dist[nx] = d + 1;
                    qu.push(nx);
                }
            }
    }
    return best;
}

int main(int argc, char** argv) {
    if (argc < 3) grader_fail("usage: check <input> <output> [ref]");
    check_output_size(argv[2]);
    FILE* fin = fopen(argv[1], "r");
    if (!fin) grader_fail("cannot open input");
    int n;
    if (fscanf(fin, "%d", &n) != 1 || n < 3) grader_fail("bad input");
    std::vector<int> p(n);
    for (int i = 0; i < n; ++i)
        if (fscanf(fin, "%d", &p[i]) != 1) grader_fail("bad input");
    fclose(fin);

    TokenReader tr(argv[2]);
    if (!tr.ok()) invalid("cannot open output");
    std::string tok;
    long long m;
    if (!tr.next(tok) || tr.lastTooLong() || !parse_int(tok, 0, 4LL * n, m))
        invalid("first token must be m with 0 <= m <= 4n");
    std::vector<int> cur = p, tmp(n);
    for (long long i = 0; i < m; ++i) {
        long long x, y;
        if (!tr.next(tok) || tr.lastTooLong() || !parse_int(tok, 1, n, x))
            invalid("operation " + std::to_string(i + 1) + ": bad x");
        if (!tr.next(tok) || tr.lastTooLong() || !parse_int(tok, 1, n, y))
            invalid("operation " + std::to_string(i + 1) + ": bad y");
        if (x + y >= n) invalid("operation " + std::to_string(i + 1) + ": x+y must be < n");
        int k = 0;
        for (int j = n - (int)y; j < n; ++j) tmp[k++] = cur[j];
        for (int j = (int)x; j < n - (int)y; ++j) tmp[k++] = cur[j];
        for (int j = 0; j < (int)x; ++j) tmp[k++] = cur[j];
        cur.swap(tmp);
    }
    if (!tr.onlyWhitespaceLeft()) invalid("extra output after the operations");

    std::vector<int> target = best_target(p);
    if (cur != target) invalid("final permutation is not the lexicographically smallest reachable one");

    double x = (double)m;
    double a = 2.0 * n + 1;
    double Lx = 60.0 * std::max(0.0, (4.0 * n - x) / (2.0 * n - 1));
    char msg[128];
    snprintf(msg, sizeof msg, "OK m=%lld n=%d", m, n);
    finish(score_min(x, a, Lx), msg);
}
