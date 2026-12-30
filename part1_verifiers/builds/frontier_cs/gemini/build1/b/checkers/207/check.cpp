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

    int64_t N = 0;
    if (!in.read_i64(N) || N < 1 || N > 2000000) {
        finish_points(0.0, "invalid N in input");
    }
    std::vector<int32_t> S(static_cast<size_t>(N));
    for (int64_t i = 0; i < N; i++) {
        int64_t v = 0;
        if (!in.read_i64(v)) finish_points(0.0, "invalid S in input");
        S[static_cast<size_t>(i)] = static_cast<int32_t>(v);
    }
    int64_t M = 0;
    if (!in.read_i64(M) || M < 0 || M > 5000000) {
        finish_points(0.0, "invalid M in input");
    }

    SafeReader out(argv[2]);
    if (!out.ok()) finish_points(0.0, "failed to open output");

    int64_t R = 0;
    if (!out.read_i64(R)) finish_points(0.0, "missing R");
    if (R < 0 || R > M) finish_points(0.0, "R out of [0, M]");

    __int128 sum_dist = 0;
    for (int64_t k = 0; k < R; k++) {
        int64_t xj = 0, yj = 0;
        if (!in.read_i64(xj) || !in.read_i64(yj)) {
            finish_points(0.0, "invalid Jerry swap in input");
        }
        int64_t uk = 0, vk = 0;
        if (!out.read_i64(uk) || !out.read_i64(vk)) {
            finish_points(0.0, "unexpected EOF reading swap");
        }
        if (uk < 0 || uk >= N || vk < 0 || vk >= N) {
            finish_points(0.0, "swap index out of [0, N-1]");
        }
        std::swap(S[static_cast<size_t>(xj)], S[static_cast<size_t>(yj)]);
        std::swap(S[static_cast<size_t>(uk)], S[static_cast<size_t>(vk)]);
        int64_t diff = uk >= vk ? (uk - vk) : (vk - uk);
        sum_dist += diff;
    }

    __int128 V_reported = 0;
    if (!out.read_i128(V_reported)) {
        finish_points(0.0, "missing V on last line");
    }
    if (!out.expect_eof()) {
        finish_points(0.0, "extra trailing tokens");
    }

    __int128 V_calc = static_cast<__int128>(R) * sum_dist;
    if (V_reported != V_calc) {
        finish_points(0.0, "reported V does not match actual R * sum|u-v|");
    }

    for (int64_t i = 0; i < N; i++) {
        if (S[static_cast<size_t>(i)] != static_cast<int32_t>(i)) {
            finish_points(0.0, "final permutation is not sorted");
        }
    }

    if (V_calc == 0) {
        finish_points(100.0);
    }

    double B = 0.0, H = 0.0;
    bool has_ref = false;
    if (argc >= 4) {
        SafeReader ref(argv[3]);
        if (ref.ok() && ref.read_double(B) && ref.read_double(H)) {
            has_ref = true;
        }
    }
    if (!has_ref) {
        // Fallback if invoked without ref
        finish_points(60.0);
    }

    double v = static_cast<double>(V_calc);
    double P = 0.0;
    if (B > H) {
        double p_low = 60.0 * std::max(0.0, (B - v) / (B - H));
        if (p_low <= 60.0) {
            P = std::max(0.0, p_low);
        } else if (H > 0.0) {
            double r = H / v;
            P = std::min(100.0, 60.0 + std::log(r));
        } else {
            P = 0.0;
        }
    } else {
        if (H > 0.0 && v <= H) {
            P = std::min(100.0, 60.0 + std::log(H / v));
        } else {
            P = 0.0;
        }
    }
    finish_points(P);
    return 0;
}
