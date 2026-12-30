#include "reader.hpp"
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>

int main(int argc, char** argv) {
    if (argc < 4) fail_zero("Usage: check <in> <out> <ref>");

    BoundedReader in(argv[1], 512ULL << 20);
    if (!in.isOpen()) fail_zero("Cannot open input file");
    int64_t N = 0, M = 0;
    if (!in.readInt64(N) || !in.readInt64(M) || N < 1 || N > 1000000 || M < 0 || M > 50000000) {
        fail_zero("Invalid input header");
    }

    BoundedReader out(argv[2], 128ULL << 20);
    if (!out.isOpen()) fail_zero("Cannot open output file");

    std::vector<uint8_t> sel(static_cast<size_t>(N + 1), 0);
    int64_t K = 0;
    for (int64_t i = 1; i <= N; i++) {
        int64_t v = 0;
        if (!out.readInt64(v)) fail_zero("Missing vertex selection");
        if (v != 0 && v != 1) fail_zero("Selection must be 0 or 1");
        sel[static_cast<size_t>(i)] = static_cast<uint8_t>(v);
        K += v;
    }
    if (!out.expectEOF()) fail_zero("Extra trailing output");

    // Stream edges from input and verify independence
    for (int64_t i = 0; i < M; i++) {
        int64_t u = 0, v = 0;
        if (!in.readInt64(u) || !in.readInt64(v)) fail_zero("Truncated input edges");
        if (u < 1 || u > N || v < 1 || v > N) fail_zero("Invalid edge in input");
        if (sel[static_cast<size_t>(u)] && sel[static_cast<size_t>(v)]) {
            fail_zero("Adjacent vertices both selected");
        }
    }

    double R = 0.0;
    {
        BoundedReader ref(argv[3], 1ULL << 20);
        if (!ref.isOpen() || !ref.readDouble(R) || R <= 0.0) {
            R = 1.0;
            std::fprintf(stderr, "WARNING: reference missing, falling back to R=1\n");
        }
    }

    double dK = static_cast<double>(K);
    double P_low = 60.0 * dK / R;
    double pts = 0.0;
    if (P_low <= 60.0) {
        pts = std::max(0.0, P_low);
    } else {
        double r = dK / R;
        pts = std::min(100.0, 60.0 + std::log(r));
    }
    emit_points(pts);
}
