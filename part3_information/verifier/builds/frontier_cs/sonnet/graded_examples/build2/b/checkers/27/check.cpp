// Checker for 27: rectangle-free point sets in an n x m grid
#include "tok.h"
#include <vector>
#include <algorithm>

static long long isqrtll(long long x) {
    long long r = (long long)sqrtl((long double)x);
    while (r * r > x) r--;
    while ((r + 1) * (r + 1) <= x) r++;
    return r;
}

int main(int argc, char** argv) {
    if (argc < 3) { printf("usage\nPOINTS 0\n"); return 0; }
    long long n, m;
    {
        FILE* f = fopen(argv[1], "r");
        if (!f || fscanf(f, "%lld %lld", &n, &m) != 2) { printf("bad input\nPOINTS 0\n"); return 0; }
        fclose(f);
    }
    // U = floor(min(n*sqrt(m)+m, m*sqrt(n)+n, n*m))
    long long U = std::min({m + isqrtll(n * n * m), n + isqrtll(m * m * n), n * m});

    Tok t;
    if (!t.open(argv[2])) fail("cannot open output");
    char b[64];
    if (t.next(b, sizeof b) != 1) fail("missing k");
    long long k;
    if (!parseLL(b, k)) fail("k not an integer");
    if (k < 0 || k > n * m) fail("k out of range");
    std::vector<std::pair<int, int>> pts;
    pts.reserve(k);
    for (long long i = 0; i < k; i++) {
        long long r, c;
        if (t.next(b, sizeof b) != 1 || !parseLL(b, r)) fail("missing / malformed row");
        if (t.next(b, sizeof b) != 1 || !parseLL(b, c)) fail("missing / malformed column");
        if (r < 1 || r > n || c < 1 || c > m) fail("point out of the grid");
        pts.push_back({(int)(r - 1), (int)(c - 1)});
    }
    if (!t.atEof()) fail("extra tokens after the points");
    // transpose so that the "column" dimension is the smaller one
    long long R = n, C = m;
    if (C > R) {
        std::swap(R, C);
        for (auto& p : pts) std::swap(p.first, p.second);
    }
    std::sort(pts.begin(), pts.end());
    for (size_t i = 1; i < pts.size(); i++)
        if (pts[i] == pts[i - 1]) fail("duplicate point");
    std::vector<unsigned char> seen((size_t)C * C, 0);
    size_t i = 0;
    while (i < pts.size()) {
        size_t j = i;
        while (j < pts.size() && pts[j].first == pts[i].first) j++;
        for (size_t a = i; a < j; a++)
            for (size_t c2 = a + 1; c2 < j; c2++) {
                size_t idx = (size_t)pts[a].second * C + pts[c2].second;
                if (seen[idx]) fail("four points form an axis-parallel rectangle");
                seen[idx] = 1;
            }
        i = j;
    }
    double x = (double)k, Ud = (double)U;
    double L = 100.0 * std::min(1.0, std::max(0.0, x / (1.5 * Ud)));
    double P;
    if (L <= 60.0) P = L;
    else P = std::min(100.0, 60.0 + log(x / (0.9 * Ud)));
    printf("k=%lld U=%lld\n", k, U);
    emit(P);
    return 0;
}
