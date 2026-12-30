// Checker for problem 111: subset of [1,n] with pairwise distinct XORs.
#include "checklib.h"

using namespace chk;

// Stored reference set sizes, keyed by n (fallback when the reference file is unavailable).
static long long storedR(long long n) {
    static const long long T[][2] = {{4194304, 2048}, {8388608, 2048}, {5827698, 2048}, {6358178, 2048},
                                     {9847922, 2404}, {6552200, 2048}, {7113992, 2048}, {4843011, 2048},
                                     {7959139, 2048}, {9396918, 2294}};
    for (auto &t : T)
        if (t[0] == n) return t[1];
    return -1;
}

int main(int argc, char **argv) {
    usageCheck(argc);
    Reader in(argv[1]);
    long long n;
    if (!in.readLooseInt(n) || n < 1 || n > 10000000) finish(0.0, "bad test input");

    long long R = -1;
    {
        std::string ref = slurp(argc > 3 ? argv[3] : nullptr), v;
        if (refValue(ref, "R", v)) R = std::atoll(v.c_str());
        if (R <= 0) R = storedR(n);
        if (R <= 0) finish(0.0, fmt("no reference size known for n=%lld (checker misconfigured)", n));
    }

    int bits = 0;
    while ((1LL << bits) <= n) ++bits;  // all values (and XORs) are < 2^bits
    const long long xorRange = 1LL << bits;

    Reader out(argv[2]);
    checkOutputFile(out);
    long long m;
    if (out.readInt(m, 0, n) != TOK_OK) reject("first token must be an integer m with 0 <= m <= n");
    // Pigeonhole: more than 2^bits - 1 pairs cannot have distinct nonzero XORs below 2^bits.
    if (m * (m - 1) / 2 > xorRange - 1) reject(fmt("m=%lld is too large for distinct XORs below 2^%d", m, bits));

    std::vector<int> a(m);
    std::vector<unsigned char> seenVal(n + 1, 0);
    for (long long i = 0; i < m; ++i) {
        long long v;
        if (out.readInt(v, 1, n) != TOK_OK) reject(fmt("element %lld: missing or not an integer in [1,n]", i + 1));
        if (seenVal[v]) reject(fmt("element %lld: duplicate value %lld", i + 1, v));
        seenVal[v] = 1;
        a[i] = (int)v;
    }
    if (!out.atEOF()) reject("extra content after the m elements");

    std::vector<unsigned long long> seen((xorRange + 63) / 64, 0);
    for (long long i = 0; i < m; ++i)
        for (long long j = i + 1; j < m; ++j) {
            unsigned x = (unsigned)(a[i] ^ a[j]);
            unsigned long long bit = 1ULL << (x & 63);
            if (seen[x >> 6] & bit)
                reject(fmt("XOR value %u occurs twice (elements %lld and %lld)", x, i + 1, j + 1));
            seen[x >> 6] |= bit;
        }

    double X = (double)m;
    double P = bandScore(60.0 * X / (double)R, X / (double)R);
    finish(P, fmt("OK: |S|=%lld R=%lld n=%lld", m, R, n));
}
