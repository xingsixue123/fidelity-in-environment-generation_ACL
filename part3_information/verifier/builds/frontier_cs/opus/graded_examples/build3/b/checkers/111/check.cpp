// Checker for problem 111: Distinct Pairwise XOR Set.
// usage: check <input> <output> <ref>
// ref file: one integer R (reference set size).
#include "chk.h"
#include <cstdint>
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 4) reject("usage: check in out ref");
    std::vector<std::string> in = readAllTokens(argv[1], 4);
    long long n;
    if (in.empty() || !Reader::parseInt(in[0], n) || n < 1) reject("bad input");

    // Reference size R.
    long long R = 0;
    {
        std::vector<std::string> rf = readAllTokens(argv[3], 4);
        if (!rf.empty()) Reader::parseInt(rf[0], R);
    }
    if (R <= 0) {
        // Fallback (should not happen for the official tests):
        // the bound floor(sqrt(n/2)) as a reference.
        long long k = (long long)std::sqrt((double)n / 2.0);
        while (2 * (k + 1) * (k + 1) <= n) k++;
        while (k > 0 && 2 * k * k > n) k--;
        R = std::max(1LL, k);
    }

    Reader out;
    if (!out.open(argv[2])) reject("cannot open output");
    long long m;
    if (!out.readInt(m)) reject("cannot read m");
    if (m < 0) reject("negative m");
    if (m > n) reject("m exceeds n, elements cannot be distinct");

    // Required lower bound: |S| >= floor(sqrt(n/2)).
    long long need = (long long)std::sqrt((double)n / 2.0);
    while (2 * (need + 1) * (need + 1) <= n) need++;
    while (need > 0 && 2 * need * need > n) need--;
    if (m < need) {
        char buf[128];
        std::snprintf(buf, sizeof buf, "m=%lld below required floor(sqrt(n/2))=%lld", m, need);
        reject(buf);
    }

    // XOR values of numbers in [1,n] lie in [0, P-1], P = next power of two > n.
    uint64_t P = 1;
    while (P <= (uint64_t)n) P <<= 1;
    // pigeonhole: m(m-1)/2 distinct non-zero XORs must fit in P-1 values
    if ((unsigned long long)m * (unsigned long long)(m - (m > 0)) / 2ULL > P - 1)
        reject("too many elements for distinct XORs (pigeonhole)");

    std::vector<uint32_t> a;
    a.reserve((size_t)m);
    std::vector<uint8_t> used((size_t)n + 1, 0);
    for (long long i = 0; i < m; i++) {
        long long v;
        if (!out.readInt(v)) reject("cannot read element / fewer than m elements");
        if (v < 1 || v > n) reject("element out of range [1,n]");
        if (used[(size_t)v]) reject("duplicate element");
        used[(size_t)v] = 1;
        a.push_back((uint32_t)v);
    }
    if (!out.atEOF()) reject("extra data after the set");

    std::vector<uint64_t> seen((P + 63) / 64, 0);
    for (size_t i = 0; i < a.size(); i++) {
        for (size_t j = 0; j < i; j++) {
            uint32_t x = a[i] ^ a[j];
            uint64_t bit = 1ULL << (x & 63);
            uint64_t& w = seen[x >> 6];
            if (w & bit) reject("two pairs share the same XOR value");
            w |= bit;
        }
    }

    double X = (double)m, A = (double)R;
    double L = 60.0 * X / A;
    double pts = (L <= 60.0) ? L : upperMax(X, A);
    char buf[160];
    std::snprintf(buf, sizeof buf, "valid: m=%lld R=%lld", m, R);
    finish(pts, buf);
}
