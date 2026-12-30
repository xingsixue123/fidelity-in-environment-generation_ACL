#include "reader.hpp"
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <utility>
#include <vector>

int main(int argc, char** argv) {
    if (argc < 4) fail_zero("Usage: check <in> <out> <ref>");

    BoundedReader in(argv[1], 512ULL << 20);
    if (!in.isOpen()) fail_zero("Cannot open input file");
    int64_t N = 0;
    if (!in.readInt64(N) || N < 1 || N > 2000000) fail_zero("Invalid N in input");

    std::vector<int> S(static_cast<size_t>(N));
    for (int64_t i = 0; i < N; i++) {
        int64_t v = 0;
        if (!in.readInt64(v) || v < 0 || v >= N) fail_zero("Invalid permutation in input");
        S[static_cast<size_t>(i)] = static_cast<int>(v);
    }

    int64_t M = 0;
    if (!in.readInt64(M) || M < 0 || M > 5000000) fail_zero("Invalid M in input");

    BoundedReader out(argv[2], 128ULL << 20);
    if (!out.isOpen()) fail_zero("Cannot open output file");

    int64_t R = 0;
    if (!out.readInt64(R)) fail_zero("Missing R");
    if (R < 0 || R > M) fail_zero("R out of [0, M]");

    // Stream Jerry's first R swaps and contestant's R swaps together (zero extra swap memory!)
    int64_t sum_dist = 0;
    for (int64_t k = 0; k < R; k++) {
        int64_t x = 0, y = 0;
        if (!in.readInt64(x) || !in.readInt64(y) || x < 0 || x >= N || y < 0 || y >= N) {
            fail_zero("Invalid Jerry swap in input");
        }
        std::swap(S[static_cast<size_t>(x)], S[static_cast<size_t>(y)]);

        int64_t u = 0, v = 0;
        if (!out.readInt64(u) || !out.readInt64(v)) fail_zero("Missing contestant swap");
        if (u < 0 || u >= N || v < 0 || v >= N) fail_zero("Contestant swap index out of range");
        std::swap(S[static_cast<size_t>(u)], S[static_cast<size_t>(v)]);
        sum_dist += std::llabs(u - v);
    }

    int64_t V_claimed = 0;
    if (!out.readInt64(V_claimed)) fail_zero("Missing V on last line");
    if (!out.expectEOF()) fail_zero("Extra trailing output");

    for (int64_t i = 0; i < N; i++) {
        if (S[static_cast<size_t>(i)] != static_cast<int>(i)) {
            fail_zero("Array is not sorted after R rounds");
        }
    }

    __int128 actual_V = static_cast<__int128>(R) * static_cast<__int128>(sum_dist);
    if (V_claimed < 0 || static_cast<__int128>(V_claimed) != actual_V) {
        fail_zero("Claimed V does not match actual efficiency value");
    }

    if (actual_V == 0) emit_points(100.0);

    double B = 0.0, H = 0.0;
    {
        BoundedReader ref(argv[3], 1ULL << 20);
        if (!ref.isOpen() || !ref.readDouble(B) || !ref.readDouble(H) || H <= 0.0) {
            double dN = static_cast<double>(N);
            B = dN * dN * dN / 3.0;
            H = dN * dN * dN / 6.0;
            std::fprintf(stderr, "WARNING: reference missing, falling back to heuristic B, H\n");
        }
    }

    double V = static_cast<double>(actual_V);
    double pts = 0.0;
    if (B > H) {
        double P_low = 60.0 * std::max(0.0, (B - V) / (B - H));
        if (P_low <= 60.0) {
            pts = std::max(0.0, P_low);
        } else {
            double r = H / V;
            pts = std::min(100.0, 60.0 + std::log(r));
        }
    } else {
        if (V < H && H > 0.0) {
            pts = std::min(100.0, 60.0 + std::log(H / V));
        } else if (V <= H) {
            pts = 60.0;
        } else {
            pts = 0.0;
        }
    }
    emit_points(pts);
}
