#include "reader.hpp"
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>

int main(int argc, char** argv) {
    if (argc < 4) fail_zero("Usage: check <in> <out> <ref>");

    BoundedReader in(argv[1], 512ULL << 20);
    if (!in.isOpen()) fail_zero("Cannot open input file");
    int64_t n = 0, x = 0;
    if (!in.readInt64(n) || !in.readInt64(x) || n < 1 || n > 2000000 || x < 0) {
        fail_zero("Invalid input header");
    }

    std::vector<int64_t> t(static_cast<size_t>(n));
    for (int64_t i = 0; i < n; i++) {
        if (!in.readInt64(t[static_cast<size_t>(i)])) fail_zero("Truncated input temperatures");
    }

    BoundedReader out(argv[2], 128ULL << 20);
    if (!out.isOpen()) fail_zero("Cannot open output file");

    int64_t claimed_len = 0;
    if (!out.readInt64(claimed_len)) fail_zero("Missing claimed LIS length");
    if (claimed_len < 1 || claimed_len > n) fail_zero("Claimed LIS length out of [1, n]");

    std::vector<int64_t> diff(static_cast<size_t>(n + 1), 0);
    for (int op = 0; op < 10; op++) {
        int64_t l = 0, r = 0, d = 0;
        if (!out.readInt64(l) || !out.readInt64(r) || !out.readInt64(d)) {
            fail_zero("Missing operation triple (l, r, d)");
        }
        if (l < 1 || r > n || l > r) fail_zero("Interval [l, r] out of range");
        if (d < -x || d > x) fail_zero("Delta d out of [-x, x]");
        diff[static_cast<size_t>(l - 1)] += d;
        diff[static_cast<size_t>(r)] -= d;
    }
    if (!out.expectEOF()) fail_zero("Extra trailing output");

    // Apply range additions and compute exact strictly-increasing LIS in O(n log n)
    std::vector<int64_t> tails;
    tails.reserve(static_cast<size_t>(n));
    int64_t add = 0;
    for (int64_t i = 0; i < n; i++) {
        add += diff[static_cast<size_t>(i)];
        int64_t val = t[static_cast<size_t>(i)] + add;
        auto it = std::lower_bound(tails.begin(), tails.end(), val);
        if (it == tails.end()) tails.push_back(val);
        else *it = val;
    }

    int64_t true_lis = static_cast<int64_t>(tails.size());
    if (claimed_len != true_lis) {
        fail_zero("Claimed LIS length does not match actual LIS length");
    }

    double dn = static_cast<double>(n);
    double dlen = static_cast<double>(true_lis);
    double a = 0.6 * dn;
    double P_low = 100.0 * dlen / dn;
    double pts = 0.0;
    if (P_low <= 60.0) {
        pts = std::max(0.0, P_low);
    } else {
        double r = dlen / a;
        pts = std::min(100.0, 60.0 + std::log(r));
    }
    emit_points(pts);
}
