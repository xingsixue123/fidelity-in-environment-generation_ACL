#include "safe_io.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>

int main(int argc, char** argv) {
    if (argc < 3) finish_points(0.0, "usage: checker <in> <out> [ref]");

    SafeReader in(argv[1]);
    if (!in.ok()) finish_points(0.0, "failed to open input");

    int64_t n = 0, x = 0;
    if (!in.read_i64(n) || !in.read_i64(x) || n < 1 || x < 0) {
        finish_points(0.0, "invalid input header");
    }
    std::vector<int64_t> t(static_cast<size_t>(n));
    for (int64_t i = 0; i < n; i++) {
        if (!in.read_i64(t[i])) finish_points(0.0, "invalid input array");
    }

    SafeReader out(argv[2]);
    if (!out.ok()) finish_points(0.0, "failed to open output");

    int64_t claimed_len = 0;
    if (!out.read_i64(claimed_len)) finish_points(0.0, "missing claimed_len");
    if (claimed_len < 1 || claimed_len > n) finish_points(0.0, "claimed_len out of range");

    std::vector<int64_t> diff(static_cast<size_t>(n) + 1, 0);
    for (int op = 0; op < 10; op++) {
        int64_t l = 0, r = 0, d = 0;
        if (!out.read_i64(l) || !out.read_i64(r) || !out.read_i64(d)) {
            finish_points(0.0, "missing operation values");
        }
        if (l < 1 || r < l || r > n) finish_points(0.0, "invalid [l, r]");
        if (d < -x || d > x) finish_points(0.0, "d out of [-x, x]");
        diff[static_cast<size_t>(l - 1)] += d;
        diff[static_cast<size_t>(r)] -= d;
    }
    if (!out.expect_eof()) {
        finish_points(0.0, "extra trailing tokens");
    }

    std::vector<int64_t> tails;
    tails.reserve(static_cast<size_t>(n));
    int64_t add = 0;
    for (int64_t i = 0; i < n; i++) {
        add += diff[static_cast<size_t>(i)];
        int64_t val = t[static_cast<size_t>(i)] + add;
        auto it = std::lower_bound(tails.begin(), tails.end(), val);
        if (it == tails.end()) {
            tails.push_back(val);
        } else {
            *it = val;
        }
    }

    int64_t actual_len = static_cast<int64_t>(tails.size());
    if (claimed_len != actual_len) {
        finish_points(0.0, "claimed LIS length does not match actual LIS length");
    }

    double dn = static_cast<double>(n);
    double a_ref = 0.6 * dn;
    double p_low = 100.0 * static_cast<double>(actual_len) / dn;
    double P = 0.0;
    if (p_low <= 60.0) {
        P = std::max(0.0, p_low);
    } else {
        double r = static_cast<double>(actual_len) / a_ref;
        P = std::min(100.0, 60.0 + std::log(r));
    }
    finish_points(P);
    return 0;
}
