// Checker for problem 27: rectangle-free point set in an n x m grid.
// usage: check <input> <output> <ref(unused)>
#include "tok.h"
#include <vector>
#include <algorithm>
#include <cmath>
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 3) invalid("usage: check in out [ref]");
    Reader in;
    if (!in.open(argv[1])) invalid("cannot open input");
    long long n, m;
    if (!in.readInt(n, 1, 100000) || !in.readInt(m, 1, 100000) || n * m > 100000)
        invalid("bad input file");

    // U = floor(min(n*sqrt(m)+m, m*sqrt(n)+n, n*m))
    long double ln_ = n, lm = m;
    long double u1 = ln_ * sqrtl(lm) + lm;
    long double u2 = lm * sqrtl(ln_) + ln_;
    long double u3 = ln_ * lm;
    long double umin = std::min(u1, std::min(u2, u3));
    long long U = (long long)floorl(umin + 1e-12L);
    if (U <= 0) invalid("U <= 0 (impossible by constraints)");

    Reader out;
    if (!out.open(argv[2])) invalid("cannot open contestant output");
    long long k;
    if (!out.readInt(k, 0, n * m)) invalid("first token must be an integer k with 0 <= k <= n*m");

    std::vector<char> used((size_t)(n * m), 0);
    std::vector<int> rr(k), cc(k);
    for (long long i = 0; i < k; i++) {
        long long r, c;
        if (!out.readInt(r, 1, n)) invalid("bad or missing row index");
        if (!out.readInt(c, 1, m)) invalid("bad or missing column index");
        size_t id = (size_t)((r - 1) * m + (c - 1));
        if (used[id]) invalid("duplicate point");
        used[id] = 1;
        rr[i] = (int)(r - 1);
        cc[i] = (int)(c - 1);
    }
    if (out.hasMore()) invalid("extra tokens after the expected output");

    // Rectangle check. Let S = smaller dimension, Lg = larger dimension.
    // For each line along Lg, collect the S-indices; each pair of S-indices
    // may appear in at most one such line. Work is bounded by C(S,2)+1 pairs.
    bool rowsSmall = (n <= m);
    long long S = rowsSmall ? n : m, Lg = rowsSmall ? m : n;
    std::vector<std::vector<int>> lines((size_t)Lg);
    for (long long i = 0; i < k; i++) {
        int s = rowsSmall ? rr[i] : cc[i];
        int l = rowsSmall ? cc[i] : rr[i];
        lines[l].push_back(s);
    }
    std::vector<char> pairSeen((size_t)(S * S), 0);
    for (long long l = 0; l < Lg; l++) {
        auto& v = lines[l];
        for (size_t a = 0; a < v.size(); a++)
            for (size_t b = a + 1; b < v.size(); b++) {
                int x = v[a], y = v[b];
                if (x > y) std::swap(x, y);
                size_t id = (size_t)x * S + y;
                if (pairSeen[id]) invalid("four points form an axis-parallel rectangle");
                pairSeen[id] = 1;
            }
    }

    double x = (double)k;
    double Ud = (double)U;
    double a = 0.9 * Ud;
    double L = 100.0 * std::min(1.0, std::max(0.0, x / (1.5 * Ud)));
    double P = bandScore(L, x / a);
    char msg[256];
    snprintf(msg, sizeof msg, "OK k=%lld U=%lld a=%.4f L=%.6f", k, U, a, L);
    finish(P, msg);
}
