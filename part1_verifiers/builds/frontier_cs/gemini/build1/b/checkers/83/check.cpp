#include "safe_io.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <vector>

int main(int argc, char** argv) {
    if (argc < 3) finish_points(0.0, "usage: checker <in> <out> [ref]");

    SafeReader in(argv[1]);
    if (!in.ok()) finish_points(0.0, "failed to open input");

    int64_t n = 0;
    if (!in.read_i64(n) || n < 1 || n > 10000000) {
        finish_points(0.0, "invalid n in input");
    }

    SafeReader out(argv[2]);
    if (!out.ok()) finish_points(0.0, "failed to open output");

    std::vector<int8_t> f(static_cast<size_t>(n) + 1, 0);
    for (int64_t i = 1; i <= n; i++) {
        int64_t v = 0;
        if (!out.read_i64(v)) finish_points(0.0, "unexpected EOF reading f(i)");
        if (v != 1 && v != -1) finish_points(0.0, "f(i) must be +1 or -1");
        f[static_cast<size_t>(i)] = static_cast<int8_t>(v);
    }
    if (!out.expect_eof()) {
        finish_points(0.0, "extra trailing tokens");
    }

    if (f[1] != 1) {
        finish_points(0.0, "f(1) must be 1 for completely multiplicative function");
    }

    // Sieve smallest prime factor and check complete multiplicativity
    std::vector<int> spf(static_cast<size_t>(n) + 1, 0);
    std::vector<int> primes;
    primes.reserve(static_cast<size_t>(n / 10) + 16);
    for (int i = 2; i <= n; i++) {
        if (spf[i] == 0) {
            spf[i] = i;
            primes.push_back(i);
        } else {
            int p = spf[i];
            if (f[i] != static_cast<int8_t>(f[p] * f[i / p])) {
                finish_points(0.0, "not completely multiplicative");
            }
        }
        for (int p : primes) {
            int64_t prod = static_cast<int64_t>(p) * i;
            if (p > spf[i] || prod > n) break;
            spf[static_cast<size_t>(prod)] = p;
        }
    }

    int64_t pref = 0;
    int64_t M = 0;
    for (int64_t i = 1; i <= n; i++) {
        pref += f[static_cast<size_t>(i)];
        int64_t ap = pref >= 0 ? pref : -pref;
        if (ap > M) M = ap;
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
        // Fallback: Dirichlet chi_3 with f(3)=-1 achieves <= 7 at n=1e6
        R = 7.0;
    }

    if (M == 0) {
        finish_points(100.0);
    }
    double L = 60.0 * R / static_cast<double>(M);
    double P = 0.0;
    if (L <= 60.0) {
        P = std::max(0.0, L);
    } else {
        double r = R / static_cast<double>(M);
        P = std::min(100.0, 60.0 + std::log(r));
    }
    finish_points(P);
    return 0;
}
