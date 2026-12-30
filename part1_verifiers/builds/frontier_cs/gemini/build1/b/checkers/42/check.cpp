#include "safe_io.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <numeric>
#include <set>
#include <utility>
#include <vector>

namespace {

constexpr double PI = 3.141592653589793238462643383279502884;
constexpr double EPS = 1e-7;
constexpr double CUTOFF = 1.415; // > sqrt(2)

struct Square {
    double x, y;
    double c, s; // cos(theta), sin(theta)
};

inline bool violates_non_overlap(const Square& a, const Square& b) {
    double dx = b.x - a.x;
    double dy = b.y - a.y;
    // Two unit squares with center distance >= sqrt(2) cannot have overlapping interiors.
    if (dx * dx + dy * dy >= 2.0) return false;

    double cross = 0.5 * (std::fabs(a.c * b.c + a.s * b.s) + std::fabs(a.s * b.c - a.c * b.s));
    double sum_r = 0.5 + cross;

    double p1 = std::fabs(dx * a.c + dy * a.s);
    double p2 = std::fabs(-dx * a.s + dy * a.c);
    double p3 = std::fabs(dx * b.c + dy * b.s);
    double p4 = std::fabs(-dx * b.s + dy * b.c);

    double max_gap = std::max({p1, p2, p3, p4}) - sum_r;
    return max_gap < -EPS;
}

} // namespace

int main(int argc, char** argv) {
    if (argc < 3) finish_points(0.0, "usage: checker <in> <out> [ref]");

    SafeReader in(argv[1]);
    if (!in.ok()) finish_points(0.0, "failed to open input");

    int64_t n = 0;
    if (!in.read_i64(n) || n < 1 || n > 1000000) {
        finish_points(0.0, "invalid n in input");
    }

    SafeReader out(argv[2]);
    if (!out.ok()) finish_points(0.0, "failed to open output");

    double L = 0.0;
    if (!out.read_double(L) || L < 0.0) {
        finish_points(0.0, "invalid L");
    }

    std::vector<Square> sq(static_cast<size_t>(n));
    for (int64_t i = 0; i < n; i++) {
        double x = 0.0, y = 0.0, deg = 0.0;
        if (!out.read_double(x) || !out.read_double(y) || !out.read_double(deg)) {
            finish_points(0.0, "missing square parameters");
        }
        if (deg < 0.0 || deg >= 180.0) {
            finish_points(0.0, "angle out of [0, 180)");
        }
        double rad = deg * (PI / 180.0);
        double c = std::cos(rad);
        double s = std::sin(rad);
        double half_ext = 0.5 * (std::fabs(c) + std::fabs(s));

        double viol = 0.0;
        viol = std::max(viol, half_ext - x);
        viol = std::max(viol, x + half_ext - L);
        viol = std::max(viol, half_ext - y);
        viol = std::max(viol, y + half_ext - L);
        if (viol > EPS) {
            finish_points(0.0, "containment violated");
        }
        sq[static_cast<size_t>(i)] = {x, y, c, s};
    }
    if (!out.expect_eof()) {
        finish_points(0.0, "extra trailing tokens");
    }

    // Sweep-line by x to check pairwise non-overlap in O(n log n)
    std::vector<int> order(static_cast<size_t>(n));
    std::iota(order.begin(), order.end(), 0);
    std::sort(order.begin(), order.end(), [&](int i, int j) {
        if (sq[i].x != sq[j].x) return sq[i].x < sq[j].x;
        return sq[i].y < sq[j].y;
    });

    std::set<std::pair<double, int>> active;
    size_t left = 0;
    for (size_t idx = 0; idx < static_cast<size_t>(n); idx++) {
        int cur = order[idx];
        double cx = sq[cur].x;
        double cy = sq[cur].y;
        while (left < idx && sq[order[left]].x < cx - CUTOFF) {
            int rem = order[left++];
            active.erase({sq[rem].y, rem});
        }
        auto it = active.lower_bound({cy - CUTOFF, -1});
        while (it != active.end() && it->first <= cy + CUTOFF) {
            if (violates_non_overlap(sq[cur], sq[it->second])) {
                finish_points(0.0, "non-overlap violated");
            }
            ++it;
        }
        active.insert({cy, cur});
    }

    // Scoring
    int64_t rt = static_cast<int64_t>(std::llround(std::sqrt(static_cast<double>(n))));
    if (rt * rt == n) {
        if (L <= static_cast<double>(rt) + 1e-12) {
            finish_points(100.0);
        } else {
            finish_points(0.0);
        }
    }

    double s_n = 0.0;
    bool has_ref = false;
    if (argc >= 4) {
        SafeReader ref(argv[3]);
        if (ref.ok() && ref.read_double(s_n) && s_n > 0.0) {
            has_ref = true;
        }
    }
    if (!has_ref) {
        // Fallback if invoked without a ref file
        s_n = std::ceil(std::sqrt(static_cast<double>(n)));
    }

    if (L == 0.0) {
        finish_points(100.0);
    }
    double L_val = 60.0 * s_n / L;
    double P = 0.0;
    if (L_val <= 60.0) {
        P = std::max(0.0, L_val);
    } else {
        double r = s_n / L;
        P = std::min(100.0, 60.0 + std::log(r));
    }
    finish_points(P);
    return 0;
}
