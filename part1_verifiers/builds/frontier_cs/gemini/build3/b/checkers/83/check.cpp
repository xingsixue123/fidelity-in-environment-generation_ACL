#include "reader.hpp"
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <vector>

int main(int argc, char** argv) {
    if (argc < 4) fail_zero("Usage: check <in> <out> <ref>");

    BoundedReader in(argv[1], 512ULL << 20);
    if (!in.isOpen()) fail_zero("Cannot open input file");
    int64_t n = 0;
    if (!in.readInt64(n) || n < 1 || n > 20000000) fail_zero("Invalid n in input");

    BoundedReader out(argv[2], 128ULL << 20);
    if (!out.isOpen()) fail_zero("Cannot open output file");

    std::vector<int8_t> f(static_cast<size_t>(n + 1), 0);
    for (int64_t i = 1; i <= n; i++) {
        int64_t v = 0;
        if (!out.readInt64(v)) fail_zero("Missing value f(i)");
        if (v != 1 && v != -1) fail_zero("Value not in {-1, 1}");
        f[static_cast<size_t>(i)] = static_cast<int8_t>(v);
    }
    if (!out.expectEOF()) fail_zero("Extra trailing output");

    if (f[1] != 1) fail_zero("f(1) must be 1");

    // Verify complete multiplicativity via linear sieve (smallest prime factor)
    std::vector<int> spf(static_cast<size_t>(n + 1), 0);
    std::vector<int> primes;
    primes.reserve(static_cast<size_t>(n / 10 + 16));
    for (int i = 2; i <= n; i++) {
        if (spf[i] == 0) {
            spf[i] = i;
            primes.push_back(i);
        } else {
            int p = spf[i];
            if (f[i] != f[p] * f[i / p]) {
                fail_zero("Not completely multiplicative");
            }
        }
        for (int p : primes) {
            if (p > spf[i] || 1LL * i * p > n) break;
            spf[i * p] = p;
        }
    }

    int64_t cur = 0, M = 0;
    for (int64_t i = 1; i <= n; i++) {
        cur += f[static_cast<size_t>(i)];
        int64_t a = std::llabs(cur);
        if (a > M) M = a;
    }

    double R = 0.0;
    {
        BoundedReader ref(argv[3], 1ULL << 20);
        if (!ref.isOpen() || !ref.readDouble(R) || R <= 0.0) {
            R = 5.0;
            std::fprintf(stderr, "WARNING: reference missing, falling back to R=5\n");
        }
    }

    double pts = 0.0;
    if (M == 0) {
        pts = 100.0;
    } else {
        double x = static_cast<double>(M);
        double L = 60.0 * R / x;
        if (L <= 60.0) {
            pts = L;
        } else {
            double r = R / x;
            pts = std::min(100.0, 60.0 + std::log(r));
        }
    }
    emit_points(pts);
}
