// Problem 27: maximum rectangle-free point set in an n x m grid.
#include "common.h"
using namespace cc;

static long long isqrt_ll(long long x) {
    long long r = (long long)std::sqrt((double)x);
    while (r * r > x) r--;
    while ((r + 1) * (r + 1) <= x) r++;
    return r;
}

void run(const char* inPath, const char* outPath, const char*) {
    Input in(inPath);
    long long n = in.ll(), m = in.ll();
    Reader R;
    if (!R.open(outPath)) invalid("cannot open output");
    long long k;
    if (!rd_int(R, k)) invalid("bad first token (k)");
    if (k < 0 || k > n * m) invalid("k out of range");

    // lines are indexed by the longer dimension, entries by the shorter one
    bool rowsShort = (n <= m);
    long long S = std::min(n, m), Lg = std::max(n, m);
    std::vector<char> seen((size_t)(n * m), 0);
    std::vector<std::vector<int>> line((size_t)Lg);
    for (long long i = 0; i < k; i++) {
        long long r, c;
        if (!rd_int(R, r) || !rd_int(R, c)) invalid("missing / malformed coordinate");
        if (r < 1 || r > n || c < 1 || c > m) invalid("coordinate out of range");
        size_t id = (size_t)((r - 1) * m + (c - 1));
        if (seen[id]) invalid("duplicate point");
        seen[id] = 1;
        if (rowsShort) line[c - 1].push_back((int)(r - 1));
        else line[r - 1].push_back((int)(c - 1));
    }
    if (!R.rest_blank()) invalid("extra content after the k points");

    // a rectangle exists iff two different "short" indices co-occur in two different lines
    std::vector<char> pairSeen((size_t)(S * S), 0);
    for (long long l = 0; l < Lg; l++) {
        auto& v = line[l];
        for (size_t a = 0; a < v.size(); a++)
            for (size_t b = a + 1; b < v.size(); b++) {
                int x = v[a], y = v[b];
                if (x > y) std::swap(x, y);
                char& cell = pairSeen[(size_t)x * S + y];
                if (cell) invalid("axis-parallel rectangle found");
                cell = 1;
            }
    }

    // scoring
    long long u1 = isqrt_ll(n * n * m) + m;   // floor(n*sqrt(m)+m)
    long long u2 = isqrt_ll(m * m * n) + n;   // floor(m*sqrt(n)+n)
    long long u3 = n * m;
    long long U = std::min(u1, std::min(u2, u3));
    double x = (double)k;
    double a = 0.9 * (double)U;
    double L = 100.0 * std::min(1.0, std::max(0.0, x / (1.5 * (double)U)));
    double P;
    if (L <= 60.0) P = L;
    else P = std::min(100.0, 60.0 + ln_(x / a));
    printf("k=%lld U=%lld\n", k, U);
    done(P);
}
