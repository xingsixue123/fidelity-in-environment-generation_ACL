#include "safe_io.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>

int main(int argc, char** argv) {
    if (argc < 3) finish_points(0.0, "usage: checker <in> <out> [ref]");

    SafeReader in(argv[1]);
    if (!in.ok()) finish_points(0.0, "failed to open input");

    int64_t N = 0, M = 0;
    if (!in.read_i64(N) || !in.read_i64(M) || N < 1 || M < 0) {
        finish_points(0.0, "invalid input header");
    }

    SafeReader out(argv[2]);
    if (!out.ok()) finish_points(0.0, "failed to open output");

    std::vector<uint8_t> sel(static_cast<size_t>(N) + 1, 0);
    int64_t K = 0;
    for (int64_t i = 1; i <= N; i++) {
        int64_t v = 0;
        if (!out.read_i64(v)) finish_points(0.0, "unexpected EOF reading vertex selection");
        if (v != 0 && v != 1) finish_points(0.0, "vertex value must be 0 or 1");
        sel[static_cast<size_t>(i)] = static_cast<uint8_t>(v);
        K += v;
    }
    if (!out.expect_eof()) {
        finish_points(0.0, "extra trailing tokens");
    }

    // Stream edges from input and verify independence
    for (int64_t e = 0; e < M; e++) {
        int64_t u = 0, v = 0;
        if (!in.read_i64(u) || !in.read_i64(v)) finish_points(0.0, "invalid edge in input");
        if (u >= 1 && u <= N && v >= 1 && v <= N && u != v) {
            if (sel[static_cast<size_t>(u)] && sel[static_cast<size_t>(v)]) {
                finish_points(0.0, "adjacent vertices both selected");
            }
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
        R = 1.0;
    }

    double p_low = 60.0 * static_cast<double>(K) / R;
    double P = 0.0;
    if (p_low <= 60.0) {
        P = std::max(0.0, p_low);
    } else {
        double r = static_cast<double>(K) / R;
        P = std::min(100.0, 60.0 + std::log(r));
    }
    finish_points(P);
    return 0;
}
