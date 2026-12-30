// Checker for problem 111 "Distinct Pairwise XOR Set".
// Usage: check <input> <contestant output> <reference file>
// Reference file: one integer R = size of the validated reference set.
#include <cstdint>
#include <map>
#include <vector>

#include "chk.h"
using namespace chk;

static long long fallbackRef(long long n) {
    // Reference sizes recovered from the owner's graded examples (used only
    // if the reference file is missing or unreadable).
    static const std::map<long long, long long> t = {
        {4194304, 2048}, {8388608, 2048}, {5827698, 2048}, {6358178, 2048}, {9847922, 2404},
        {6552200, 2048}, {7113992, 2048}, {4843011, 2048}, {7959139, 2048}, {9396918, 2294}};
    auto it = t.find(n);
    if (it != t.end()) return it->second;
    long long k = 1;  // generic fallback: 2^floor(log4(n)) (x, x^3 style construction size)
    while ((k * 2) * (k * 2) <= n) k *= 2;
    return k;
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <in> <out> [ref]");
    Reader in(argv[1]);
    long long n = needInt(in, 1, 100000000, "n (input)");

    long long R = -1;
    if (argc >= 4) {
        Reader rf(argv[3]);
        std::string t;
        long long v;
        if (rf.ok() && rf.next(t) && parseInt(t, 1, 1000000000, v)) R = v;
    }
    if (R <= 0) R = fallbackRef(n);

    Reader out(argv[2]);
    if (!out.ok()) reject("cannot open output");
    long long m = needInt(out, 0, n, "m");
    long long need = 0;  // floor(sqrt(n/2)) = largest k with 2k^2 <= n
    while (2 * (need + 1) * (need + 1) <= n) ++need;
    if (m < need) {
        char b[128];
        std::snprintf(b, sizeof b, "m=%lld is below floor(sqrt(n/2))=%lld", m, need);
        reject(b);
    }
    // All XORs of two distinct values <= 1e7 lie in [1, 2^24): more than
    // 2^24 - 1 pairs cannot be pairwise distinct (pigeonhole).
    const long long kXor = 1LL << 24;
    if (m * (m - 1) / 2 > kXor - 1) reject("too many elements: pairwise XORs cannot all be distinct");
    std::vector<uint32_t> a;
    a.reserve(static_cast<size_t>(m < 100000 ? m : 100000));
    std::vector<uint64_t> seen((n >> 6) + 2, 0);
    for (long long i = 0; i < m; ++i) {
        long long v = needInt(out, 1, n, "element");
        if (seen[v >> 6] >> (v & 63) & 1) {
            char b[128];
            std::snprintf(b, sizeof b, "duplicate element %lld", v);
            reject(b);
        }
        seen[v >> 6] |= 1ULL << (v & 63);
        a.push_back(static_cast<uint32_t>(v));
    }
    needEof(out);

    std::vector<uint64_t> xs(kXor >> 6, 0);
    for (size_t i = 0; i < a.size(); ++i)
        for (size_t j = i + 1; j < a.size(); ++j) {
            uint32_t x = a[i] ^ a[j];
            uint64_t& w = xs[x >> 6];
            uint64_t bit = 1ULL << (x & 63);
            if (w & bit) {
                char b[160];
                std::snprintf(b, sizeof b, "XOR value %u repeated (e.g. %u ^ %u)", x, a[i], a[j]);
                reject(b);
            }
            w |= bit;
        }

    double X = static_cast<double>(m);
    double L = 60.0 * X / static_cast<double>(R);
    char msg[128];
    std::snprintf(msg, sizeof msg, "valid: |S|=%lld, reference R=%lld", m, R);
    finish(bandScore(L, X / static_cast<double>(R)), msg);
}
