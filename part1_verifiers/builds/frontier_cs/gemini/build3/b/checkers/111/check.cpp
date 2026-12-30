#include "reader.hpp"
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>

int main(int argc, char** argv) {
    if (argc < 4) fail_zero("Usage: check <in> <out> <ref>");

    BoundedReader in(argv[1], 512ULL << 20);
    if (!in.isOpen()) fail_zero("Cannot open input file");
    int64_t n = 0;
    if (!in.readInt64(n) || n < 1 || n > 100000000LL) fail_zero("Invalid n in input");

    BoundedReader out(argv[2], 128ULL << 20);
    if (!out.isOpen()) fail_zero("Cannot open output file");

    int64_t m = 0;
    if (!out.readInt64(m)) fail_zero("Missing m");
    if (m < 0 || m > n) fail_zero("m out of range");

    // Pigeonhole bound: all pairwise XORs of elements in [1, n] lie in [1, B - 1] where B = 2^ceil(log2(n+1)).
    uint64_t B = 1;
    while (B <= static_cast<uint64_t>(n)) B <<= 1;
    // Check m * (m - 1) / 2 <= B - 1 using __int128 to avoid overflow
    __int128 pairs = static_cast<__int128>(m) * static_cast<__int128>(m - 1) / 2;
    if (pairs >= static_cast<__int128>(B)) {
        fail_zero("Too many elements for distinct pairwise XORs (pigeonhole)");
    }

    std::vector<uint32_t> vals(static_cast<size_t>(m));
    for (int64_t i = 0; i < m; i++) {
        int64_t v = 0;
        if (!out.readInt64(v)) fail_zero("Missing set element");
        if (v < 1 || v > n) fail_zero("Element out of [1, n]");
        vals[static_cast<size_t>(i)] = static_cast<uint32_t>(v);
    }
    if (!out.expectEOF()) fail_zero("Extra trailing output");

    // Check distinctness
    std::sort(vals.begin(), vals.end());
    for (size_t i = 1; i < vals.size(); i++) {
        if (vals[i] == vals[i - 1]) fail_zero("Duplicate element in set");
    }

    // Check all pairwise XORs are distinct using a compact bitset (2 MB for B = 2^24)
    std::vector<uint64_t> seen(static_cast<size_t>((B + 63) >> 6), 0);
    for (size_t i = 0; i < vals.size(); i++) {
        uint32_t a = vals[i];
        for (size_t j = i + 1; j < vals.size(); j++) {
            uint32_t x = a ^ vals[j];
            uint64_t mask = 1ULL << (x & 63);
            uint64_t& word = seen[x >> 6];
            if (word & mask) fail_zero("Duplicate pairwise XOR");
            word |= mask;
        }
    }

    double R = 0.0;
    {
        BoundedReader ref(argv[3], 1ULL << 20);
        if (!ref.isOpen() || !ref.readDouble(R) || R <= 0.0) {
            R = std::max(1.0, std::floor(std::sqrt(static_cast<double>(n) / 2.0)));
            std::fprintf(stderr, "WARNING: reference missing, falling back to floor(sqrt(n/2))\n");
        }
    }

    double X = static_cast<double>(m);
    double L = 60.0 * X / R;
    double pts = 0.0;
    if (L <= 60.0) {
        pts = std::max(0.0, L);
    } else {
        double r = X / R;
        pts = std::min(100.0, 60.0 + std::log(r));
    }
    emit_points(pts);
}
