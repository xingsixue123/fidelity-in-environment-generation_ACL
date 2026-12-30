// Problem 111: subset of [1,n] with pairwise-distinct XORs; score by size vs stored reference size R.
#include "common.h"
using namespace std;

// fallback reference sizes keyed by n (same values as ref/<case>.ref)
static long long fallbackR(long long n) {
    static const std::map<long long, long long> T = {
        {4194304, 2048}, {8388608, 2048}, {5827698, 2048}, {6358178, 2048}, {9847922, 2404},
        {6552200, 2048}, {7113992, 2048}, {4843011, 2048}, {7959139, 2048}, {9396918, 2294}};
    auto it = T.find(n);
    return it == T.end() ? -1 : it->second;
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    FileTokens in;
    long long n;
    if (!in.load(argv[1]) || !in.ll(n) || n < 1 || n > 100000000) finish(0, "bad input file");
    long long R = -1;
    if (argc >= 4) {
        FileTokens ref;
        long long r;
        if (ref.load(argv[3]) && ref.ll(r) && r > 0) R = r;
    }
    if (R <= 0) R = fallbackR(n);
    if (R <= 0) finish(0, "no reference value available");

    Out out(argv[2]);
    if (!out.f) invalid("cannot open output");
    long long m;
    if (!out.nextInt(m)) invalid("bad m");
    if (m < 0) invalid("negative m");
    if (m > n) invalid("m > n");
    int bits = 0;
    while ((1LL << bits) <= n) bits++;                // XOR of two numbers in [1,n] is in [1, 2^bits - 1]
    long long maxPairs = (1LL << bits) - 1;
    if (m * (m - 1) / 2 > maxPairs) invalid("more pairs than possible distinct XOR values");
    vector<long long> a((size_t)m);
    vector<char> seenVal((size_t)n + 1, 0);
    for (long long i = 0; i < m; i++) {
        long long v;
        if (!out.nextInt(v)) invalid("missing/malformed element");
        if (v < 1 || v > n) invalid("element out of [1,n]");
        if (seenVal[(size_t)v]) invalid("repeated element");
        seenVal[(size_t)v] = 1;
        a[(size_t)i] = v;
    }
    if (!out.onlyWhitespaceLeft()) invalid("trailing content after the last element");
    vector<uint64_t> bs(((size_t)1 << bits) / 64 + 1, 0);
    for (long long i = 0; i < m; i++)
        for (long long j = i + 1; j < m; j++) {
            uint64_t x = (uint64_t)(a[(size_t)i] ^ a[(size_t)j]);
            uint64_t& w = bs[x >> 6];
            uint64_t bit = 1ULL << (x & 63);
            if (w & bit) invalid("two pairs share the same XOR");
            w |= bit;
        }
    double P = scoreMax((double)m, (double)R);
    char msg[200];
    snprintf(msg, sizeof msg, "valid X=%lld R=%lld", m, R);
    finish(P, msg);
}
