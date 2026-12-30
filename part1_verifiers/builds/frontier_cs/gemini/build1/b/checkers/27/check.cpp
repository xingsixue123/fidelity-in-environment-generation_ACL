#include "safe_io.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>

int main(int argc, char** argv) {
    if (argc < 3) finish_points(0.0, "usage: checker <in> <out> [ref]");

    SafeReader in(argv[1]);
    if (!in.ok()) finish_points(0.0, "failed to open input");

    int64_t n = 0, m = 0;
    if (!in.read_i64(n) || !in.read_i64(m) || n < 1 || m < 1) {
        finish_points(0.0, "invalid input");
    }

    SafeReader out(argv[2]);
    if (!out.ok()) finish_points(0.0, "failed to open output");

    int64_t k = 0;
    if (!out.read_i64(k)) finish_points(0.0, "missing k");
    if (k < 0 || k > n * m) finish_points(0.0, "k out of range");

    bool swap_dims = (n > m);
    int64_t small_dim = swap_dims ? m : n;
    int64_t large_dim = swap_dims ? n : m;

    // Pigeonhole bound: even before checking rectangles, k <= n*m <= 100000 in tests.
    std::vector<uint8_t> used(static_cast<size_t>(n) * static_cast<size_t>(m), 0);
    std::vector<std::vector<int>> cols(static_cast<size_t>(large_dim));

    for (int64_t i = 0; i < k; i++) {
        int64_t r = 0, c = 0;
        if (!out.read_i64(r) || !out.read_i64(c)) {
            finish_points(0.0, "unexpected EOF reading point");
        }
        if (r < 1 || r > n || c < 1 || c > m) {
            finish_points(0.0, "point out of bounds");
        }
        size_t idx = static_cast<size_t>(r - 1) * static_cast<size_t>(m) + static_cast<size_t>(c - 1);
        if (used[idx]) {
            finish_points(0.0, "duplicate point");
        }
        used[idx] = 1;
        int s = static_cast<int>(swap_dims ? (c - 1) : (r - 1));
        int l = static_cast<int>(swap_dims ? (r - 1) : (c - 1));
        cols[l].push_back(s);
    }
    if (!out.expect_eof()) {
        finish_points(0.0, "extra trailing tokens");
    }

    // Check for any axis-parallel rectangle in O(k + small_dim^2).
    // By Pigeonhole Principle, at most small_dim*(small_dim-1)/2 + 1 pair checks occur.
    std::vector<uint8_t> seen_pair(static_cast<size_t>(small_dim) * static_cast<size_t>(small_dim), 0);
    for (int64_t l = 0; l < large_dim; l++) {
        const auto& v = cols[l];
        size_t sz = v.size();
        for (size_t i = 0; i < sz; i++) {
            for (size_t j = i + 1; j < sz; j++) {
                int a = v[i], b = v[j];
                if (a > b) std::swap(a, b);
                size_t pid = static_cast<size_t>(a) * static_cast<size_t>(small_dim) + static_cast<size_t>(b);
                if (seen_pair[pid]) {
                    finish_points(0.0, "axis-parallel rectangle found");
                }
                seen_pair[pid] = 1;
            }
        }
    }

    // Scoring
    long double dn = static_cast<long double>(n);
    long double dm = static_cast<long double>(m);
    long double u1 = dn * std::sqrt(dm) + dm;
    long double u2 = dm * std::sqrt(dn) + dn;
    long double u3 = dn * dm;
    long double U = std::floor(std::min({u1, u2, u3}));
    if (U <= 0.0L) finish_points(0.0, "invalid U");

    double a = 0.9 * static_cast<double>(U);
    double x = static_cast<double>(k);
    double L = 100.0 * std::min(1.0, std::max(0.0, x / (1.5 * static_cast<double>(U))));

    double P = 0.0;
    if (L <= 60.0) {
        P = L;
    } else {
        double r = x / a;
        P = std::min(100.0, 60.0 + std::log(r));
    }
    finish_points(P);
    return 0;
}
