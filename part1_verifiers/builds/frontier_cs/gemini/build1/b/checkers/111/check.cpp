#include "safe_io.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>

int main(int argc, char** argv) {
    if (argc < 3) finish_points(0.0, "usage: checker <in> <out> [ref]");

    SafeReader in(argv[1]);
    if (!in.ok()) finish_points(0.0, "failed to open input");

    int64_t n = 0;
    if (!in.read_i64(n) || n < 1 || n > 20000000) {
        finish_points(0.0, "invalid n in input");
    }

    SafeReader out(argv[2]);
    if (!out.ok()) finish_points(0.0, "failed to open output");

    int64_t m = 0;
    if (!out.read_i64(m)) finish_points(0.0, "missing m");
    if (m < 0 || m > n) finish_points(0.0, "m out of range");

    // Smallest power of 2 strictly greater than n
    uint64_t B = 1;
    while (B <= static_cast<uint64_t>(n)) B <<= 1;

    // Pigeonhole bound: all pairwise XORs lie in [1, B - 1]
    unsigned __int128 pairs = static_cast<unsigned __int128>(m) * static_cast<unsigned __int128>(m > 0 ? m - 1 : 0) / 2;
    if (pairs > B - 1) {
        finish_points(0.0, "m exceeds pigeonhole bound for distinct pairwise XORs");
    }

    std::vector<uint32_t> a;
    a.reserve(static_cast<size_t>(m));
    std::vector<uint64_t> seen_val((static_cast<size_t>(n) + 64) / 64, 0);

    for (int64_t i = 0; i < m; i++) {
        int64_t v = 0;
        if (!out.read_i64(v)) finish_points(0.0, "unexpected EOF reading elements");
        if (v < 1 || v > n) finish_points(0.0, "element out of [1, n]");
        size_t idx = static_cast<size_t>(v);
        uint64_t mask = 1ULL << (idx & 63);
        if (seen_val[idx >> 6] & mask) {
            finish_points(0.0, "duplicate element in S");
        }
        seen_val[idx >> 6] |= mask;
        a.push_back(static_cast<uint32_t>(v));
    }
    if (!out.expect_eof()) {
        finish_points(0.0, "extra trailing tokens");
    }

    // Check pairwise XOR distinctness using a bitset of size B (<= 2 MB for n <= 10^7)
    std::vector<uint64_t> seen_xor(static_cast<size_t>((B + 63) / 64), 0);
    size_t sz = a.size();
    for (size_t i = 0; i < sz; i++) {
        uint32_t ai = a[i];
        for (size_t j = i + 1; j < sz; j++) {
            uint32_t x = ai ^ a[j];
            uint64_t mask = 1ULL << (x & 63);
            if (seen_xor[x >> 6] & mask) {
                finish_points(0.0, "duplicate pairwise XOR");
            }
            seen_xor[x >> 6] |= mask;
        }
    }

    double R = 0.0;
    bool has_ref = false;
    if (argc >= 4) {
        SafeReader ref(argv[3]);
        if (ref.ok() && ref.read_double(R) && R > 0.0) {
            has_ref = true;
        }
    }
    if (!has_ref) {
        R = std::max(1.0, std::floor(std::sqrt(static_cast<double>(n) / 2.0)));
    }

    double X = static_cast<double>(m);
    double L = 60.0 * X / R;
    double P = 0.0;
    if (L <= 60.0) {
        P = std::max(0.0, L);
    } else {
        double r = X / R;
        P = std::min(100.0, 60.0 + std::log(r));
    }
    finish_points(P);
    return 0;
}
