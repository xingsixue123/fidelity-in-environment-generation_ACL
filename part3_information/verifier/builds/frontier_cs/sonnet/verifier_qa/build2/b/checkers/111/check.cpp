// Problem 111: subset of {1..n} with pairwise distinct XORs; score by size vs stored reference size R.
#include "common.h"
using namespace cc;

// stored reference sizes (owner supplied), keyed by n (fallback if the ref file is missing/empty)
static const struct { long long n, R; } TABLE[] = {
    {4194304, 2048}, {8388608, 2048}, {5827698, 2048}, {6358178, 2048}, {9847922, 2404},
    {6552200, 2048}, {7113992, 2048}, {4843011, 2048}, {7959139, 2048}, {9396918, 2294},
};

static bool read_ref_int(const char* path, long long& v) {
    Reader R;
    if (!path[0] || !R.open(path)) return false;
    return rd_int(R, v) && v > 0;
}

void run(const char* inPath, const char* outPath, const char* refPath) {
    Input in(inPath);
    long long n = in.ll();
    long long Rref = 0;
    if (!read_ref_int(refPath, Rref)) {
        Rref = 0;
        for (auto& t : TABLE) if (t.n == n) Rref = t.R;
        if (Rref <= 0) {   // last resort: the minimum size required by the statement
            Rref = std::max<long long>(1, (long long)std::floor(std::sqrt((double)n / 2.0)));
            printf("NOTE: no stored reference found, using floor(sqrt(n/2))\n");
        }
    }
    if (n < 1 || n > (1LL << 30)) { printf("INTERNAL: unsupported n\n"); done(0.0); }

    Reader R;
    if (!R.open(outPath)) invalid("cannot open output");
    long long m;
    if (!rd_int(R, m)) invalid("bad first token (m)");
    if (m < 0 || m > n) invalid("m out of range");
    int bits = 0;
    while ((1LL << bits) <= n) bits++;                       // all values < 2^bits
    long long maxPairs = (1LL << bits) - 1;                  // distinct non-zero XOR values available
    if (m * (m - 1) / 2 > maxPairs) invalid("m too large to have pairwise distinct XORs");

    std::vector<int> a((size_t)m);
    std::vector<char> used((size_t)n + 1, 0);
    for (long long i = 0; i < m; i++) {
        long long v;
        if (!rd_int(R, v)) invalid("missing / malformed element");
        if (v < 1 || v > n) invalid("element out of [1,n]");
        if (used[v]) invalid("duplicate element");
        used[v] = 1;
        a[i] = (int)v;
    }
    if (!R.rest_blank()) invalid("extra content after m elements");
    std::vector<uint64_t> seen(((size_t)1 << bits) / 64 + 1, 0);
    for (long long i = 0; i < m; i++)
        for (long long j = i + 1; j < m; j++) {
            unsigned x = (unsigned)(a[i] ^ a[j]);
            uint64_t& w = seen[x >> 6];
            uint64_t b = 1ULL << (x & 63);
            if (w & b) invalid("two pairs share the same XOR");
            w |= b;
        }
    double X = (double)m, Rr = (double)Rref;
    double L = 60.0 * X / Rr;
    double P = (L <= 60.0) ? L : std::min(100.0, 60.0 + ln_(X / Rr));
    printf("X=%lld R=%lld\n", m, Rref);
    done(P);
}
