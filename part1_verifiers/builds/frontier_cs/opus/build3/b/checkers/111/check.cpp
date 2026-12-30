// Checker for problem 111: subset of {1..n} with pairwise-distinct XORs, |S| >= floor(sqrt(n/2)).
#include "checklib.h"
#include <vector>
#include <cmath>
#include <map>
using namespace chk;

// Fallback reference sizes (same values as ref/<case>.ref), keyed by n.
static const std::map<long long, long long> kFallbackRef = {
#include "fallback_ref.inc"
};

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <input> <output> [reference]");
    Reader in; if (!in.open(argv[1], false)) finish(0, "INTERNAL ERROR: cannot open input");
    in.isOutput = false;
    long long n = in.readInt(1, 10000000, "n");

    // Reference size R (> 0): from the reference file, else the embedded table, else the
    // requirement floor(sqrt(n/2)) (at least 1).
    long long need = 0;                      // floor(sqrt(n/2)) == max s with 2*s*s <= n
    while (2 * (need + 1) * (need + 1) <= n) ++need;
    long long R = -1;
    if (argc >= 4) {
        Reader rf;
        if (rf.open(argv[3], false) && !rf.seekEof()) {
            std::string tok;
            rf.token(tok, 40);
            char* e = nullptr; long long v = std::strtoll(tok.c_str(), &e, 10);
            if (e && *e == 0 && v > 0) R = v;
        }
    }
    if (R <= 0) { auto it = kFallbackRef.find(n); if (it != kFallbackRef.end()) R = it->second; }
    if (R <= 0) R = std::max(1LL, need);

    int bits = 0; while ((1LL << bits) <= n) ++bits;      // all elements and XORs are < 2^bits
    long long space = (1LL << bits) - 1;                  // number of possible nonzero XOR values

    Reader out; if (!out.open(argv[2], true)) invalid("cannot open contestant output");
    long long m = out.readInt(0, n, "m");
    // Pigeonhole: m*(m-1)/2 distinct nonzero XORs must fit in [1, 2^bits - 1].
    if (m > 1 && (m * (m - 1) / 2) > space) invalid(fmt("m=%lld is impossible: more pairs than possible XOR values", m));
    std::vector<int> a(m);
    std::vector<unsigned char> used((size_t)n + 1, 0);
    for (long long i = 0; i < m; ++i) {
        long long v = out.readInt(1, n, "element");
        if (used[v]) invalid(fmt("element %lld repeated", v));
        used[v] = 1; a[i] = (int)v;
    }
    out.expectEof();
    if (m < need) invalid(fmt("|S|=%lld is below the required floor(sqrt(n/2))=%lld", m, need));

    std::vector<uint64_t> seen(((size_t)1 << bits) / 64 + 1, 0);
    for (long long i = 0; i < m; ++i)
        for (long long j = i + 1; j < m; ++j) {
            uint32_t x = (uint32_t)(a[i] ^ a[j]);
            uint64_t bit = 1ULL << (x & 63);
            if (seen[x >> 6] & bit) invalid(fmt("XOR value %u produced by two different pairs (one is %d^%d)", x, a[i], a[j]));
            seen[x >> 6] |= bit;
        }

    double X = (double)m;
    double L = 60.0 * X / (double)R;
    double P = bandScore(L, X / (double)R);
    finish(P, fmt("OK |S|=%lld R=%lld required=%lld", m, R, need));
}
