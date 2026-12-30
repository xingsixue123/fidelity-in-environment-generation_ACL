// Checker for problem 27: rectangle-free point set in an n x m grid.
#include "checker_common.h"
using namespace chk;

static void run(const char* inP, const char* outP, const char*) {
    Reader in(inP);
    if (!in.ok()) finish(0, "cannot open input");
    long long n = needInt(in, "n"), m = needInt(in, "m");
    if (n < 1 || m < 1 || n * m > 100000) finish(0, "bad input");

    Reader out(outP);
    if (!out.ok()) reject("cannot open output");
    long long k = needInt(out, "k");
    if (k < 0 || k > n * m) reject("k out of range [0, n*m]");

    std::vector<unsigned char> used((size_t)(n * m), 0);
    std::vector<int> pr((size_t)k), pc((size_t)k);
    for (long long i = 0; i < k; ++i) {
        long long r = needInt(out, "r_i"), c = needInt(out, "c_i");
        if (r < 1 || r > n || c < 1 || c > m) reject("point out of grid");
        size_t id = (size_t)((r - 1) * m + (c - 1));
        if (used[id]) reject("duplicate point");
        used[id] = 1;
        pr[i] = (int)(r - 1);
        pc[i] = (int)(c - 1);
    }
    needEnd(out);

    // Rectangle test: let S = shorter side, Lg = longer side. Group points by the
    // long-side coordinate; inside each group enumerate pairs of short-side
    // coordinates. A rectangle exists iff some short-side pair appears in two
    // groups. At most C(S,2)+1 pairs are enumerated before a repeat is found.
    bool rowsShort = (n <= m);
    int S = (int)(rowsShort ? n : m), Lg = (int)(rowsShort ? m : n);
    std::vector<std::vector<int>> groups(Lg);
    for (long long i = 0; i < k; ++i) {
        int s = rowsShort ? pr[i] : pc[i];
        int g = rowsShort ? pc[i] : pr[i];
        groups[g].push_back(s);
    }
    std::vector<unsigned char> seen((size_t)S * S, 0);
    for (int g = 0; g < Lg; ++g) {
        auto& v = groups[g];
        for (size_t a = 0; a < v.size(); ++a)
            for (size_t b = a + 1; b < v.size(); ++b) {
                int x = std::min(v[a], v[b]), y = std::max(v[a], v[b]);
                size_t id = (size_t)x * S + y;
                if (seen[id]) reject("four points form an axis-parallel rectangle");
                seen[id] = 1;
            }
    }

    long double nn = n, mm = m;
    long double u1 = nn * sqrtl(mm) + mm, u2 = mm * sqrtl(nn) + nn, u3 = nn * mm;
    double U = (double)floorl(std::min(u1, std::min(u2, u3)));
    double K = (double)k;
    double L = 100.0 * std::min(1.0, std::max(0.0, K / (1.5 * U)));
    double a = 0.9 * U;
    double P = bandScore(L, K / a);
    char msg[256];
    std::snprintf(msg, sizeof msg, "OK k=%lld U=%.0f a=0.9U=%.1f lowband=%.6f", k, U, a, L);
    finish(P, msg);
}
CHECKER_MAIN(run)
