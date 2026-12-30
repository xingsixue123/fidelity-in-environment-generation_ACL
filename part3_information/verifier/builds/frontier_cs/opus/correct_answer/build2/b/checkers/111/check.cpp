// Checker for problem 111: subset of {1..n} with pairwise-distinct XORs.
#include "checker_common.h"
using namespace chk;

static void run(const char* inP, const char* outP, const char* refP) {
    Reader in(inP);
    if (!in.ok()) finish(0, "cannot open input");
    long long n = needInt(in, "n");
    if (n < 1 || n > 10000000) finish(0, "bad input");

    Reader ref(refP);
    long long R = 0;
    { std::string t; if (ref.ok() && ref.next(t) == 1) parseInt(t, R); }
    if (R <= 0) finish(0, "missing reference value");

    long long need = (long long)std::floor(std::sqrt((long double)n / 2.0L));
    while ((need + 1) * (need + 1) * 2 <= n) ++need;   // exact floor(sqrt(n/2))
    while (need > 0 && need * need * 2 > n) --need;

    Reader out(outP);
    if (!out.ok()) reject("cannot open output");
    long long m = needInt(out, "m");
    if (m < 0 || m > n) reject("m out of range [0, n]");
    // XORs of values <= 1e7 < 2^24 lie in [1, 2^24-1]; more pairs than that
    // cannot be distinct.
    const long long XMAX = 1LL << 24;
    if (m * (m - 1) / 2 > XMAX - 1) reject("too many elements for distinct pairwise XORs");
    std::vector<int> a((size_t)m);
    std::vector<unsigned char> used((size_t)n + 1, 0);
    for (long long i = 0; i < m; ++i) {
        long long v = needInt(out, "element");
        if (v < 1 || v > n) reject("element out of [1, n]");
        if (used[v]) reject("duplicate element");
        used[v] = 1;
        a[i] = (int)v;
    }
    needEnd(out);
    if (m < need) reject("|S| = " + std::to_string(m) + " < floor(sqrt(n/2)) = " + std::to_string(need));

    std::vector<unsigned char> seen((size_t)XMAX, 0);
    for (long long i = 0; i < m; ++i)
        for (long long j = i + 1; j < m; ++j) {
            unsigned x = (unsigned)(a[i] ^ a[j]);
            if (seen[x]) reject("two pairs share the same XOR value");
            seen[x] = 1;
        }

    double X = (double)m, Rd = (double)R;
    double L = 60.0 * X / Rd;
    double P = bandScore(L, X / Rd);
    char msg[200];
    std::snprintf(msg, sizeof msg, "OK m=%lld R=%lld required=%lld lowband=%.6f", m, R, need, L);
    finish(P, msg);
}
CHECKER_MAIN(run)
