// Checker for problem 27: rectangle-free point set in an n x m grid.
#include "checklib.h"

using namespace chk;

static long long isqrtll(long long v) {
    long long r = (long long)std::sqrt((long double)v);
    while (r > 0 && r * r > v) --r;
    while ((r + 1) * (r + 1) <= v) ++r;
    return r;
}

int main(int argc, char **argv) {
    usageCheck(argc);
    Reader in(argv[1]);
    long long n, m;
    if (!in.readLooseInt(n) || !in.readLooseInt(m) || n < 1 || m < 1 || n * m > 100000)
        finish(0.0, "bad test input");

    Reader out(argv[2]);
    checkOutputFile(out);

    const long long cells = n * m;
    long long k;
    int st = out.readInt(k, 0, cells);
    if (st != TOK_OK) reject("first token must be an integer k with 0 <= k <= n*m");

    std::vector<int> R(k), C(k);
    std::vector<unsigned char> used(cells, 0);
    for (long long i = 0; i < k; ++i) {
        long long r, c;
        if (out.readInt(r, 1, n) != TOK_OK) reject(fmt("point %lld: bad or missing row", i + 1));
        if (out.readInt(c, 1, m) != TOK_OK) reject(fmt("point %lld: bad or missing column", i + 1));
        long long id = (r - 1) * m + (c - 1);
        if (used[id]) reject(fmt("point %lld: duplicate (%lld,%lld)", i + 1, r, c));
        used[id] = 1;
        R[i] = (int)r;
        C[i] = (int)c;
    }
    if (!out.atEOF()) reject("extra content after the k points");

    // Rectangle test: group points by the coordinate of the larger dimension and enumerate
    // pairs of the smaller-dimension coordinates; a pair seen twice is a rectangle.
    // At most C(small,2)+1 pairs are enumerated (small <= 316).
    bool rowsSmall = (n <= m);
    long long small = rowsSmall ? n : m, large = rowsSmall ? m : n;
    std::vector<int> cnt(large + 2, 0);
    for (long long i = 0; i < k; ++i) cnt[(rowsSmall ? C[i] : R[i])]++;
    std::vector<int> start(large + 2, 0);
    for (long long g = 1; g <= large; ++g) start[g + 1] = start[g] + cnt[g];
    std::vector<int> items(k);
    std::vector<int> fillp(start.begin(), start.end());
    for (long long i = 0; i < k; ++i) {
        int g = rowsSmall ? C[i] : R[i];
        items[fillp[g]++] = rowsSmall ? R[i] : C[i];
    }
    std::vector<unsigned char> pairSeen((size_t)(small + 1) * (small + 1), 0);
    for (long long g = 1; g <= large; ++g) {
        int a = start[g], b = start[g + 1];
        for (int i = a; i < b; ++i)
            for (int j = i + 1; j < b; ++j) {
                int u = items[i], v = items[j];
                if (u > v) std::swap(u, v);
                size_t id = (size_t)u * (small + 1) + v;
                if (pairSeen[id]) reject("the points contain an axis-parallel rectangle");
                pairSeen[id] = 1;
            }
    }

    long long U = std::min({m + isqrtll(n * n * m), n + isqrtll(m * m * n), n * m});
    double x = (double)k;
    double a = 0.9 * (double)U;
    double low = 100.0 * std::min(1.0, std::max(0.0, x / (1.5 * (double)U)));
    double P = bandScore(low, x / a);
    finish(P, fmt("OK: k=%lld, U=%lld, a=0.9U=%.4f", k, U, a));
}
