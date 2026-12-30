#include "reader.hpp"
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <set>
#include <utility>
#include <vector>

static constexpr double PI = 3.1415926535897932384626433832795;
static constexpr double D2R = PI / 180.0;
static constexpr double EPS = 1e-7;

struct Square {
    double x, y, cs, sn;
};

int main(int argc, char** argv) {
    if (argc < 4) fail_zero("Usage: check <in> <out> <ref>");

    BoundedReader in(argv[1], 512ULL << 20);
    if (!in.isOpen()) fail_zero("Cannot open input file");
    int64_t n = 0;
    if (!in.readInt64(n) || n < 1 || n > 1000000) fail_zero("Invalid n in input");

    BoundedReader out(argv[2], 128ULL << 20);
    if (!out.isOpen()) fail_zero("Cannot open output file");

    double L = 0.0;
    if (!out.readDouble(L)) fail_zero("Missing or invalid L");
    if (L < 0.0) fail_zero("Negative L");

    std::vector<Square> sqs(static_cast<size_t>(n));
    for (int64_t i = 0; i < n; i++) {
        double x = 0.0, y = 0.0, a = 0.0;
        if (!out.readDouble(x) || !out.readDouble(y) || !out.readDouble(a)) {
            fail_zero("Missing or invalid square parameters");
        }
        if (!(0.0 <= a && a < 180.0)) fail_zero("Angle out of [0, 180)");
        double th = a * D2R;
        double cs = std::cos(th);
        double sn = std::sin(th);
        double h = 0.5 * (std::fabs(cs) + std::fabs(sn));
        double viol = std::max({-(x - h), (x + h) - L, -(y - h), (y + h) - L});
        if (viol > EPS) fail_zero("Containment violation");
        sqs[static_cast<size_t>(i)] = {x, y, cs, sn};
    }
    if (!out.expectEOF()) fail_zero("Extra trailing output");

    // Exact SAT non-overlap check via x-sweep + active y-set.
    // Two unit squares can only overlap (even with eps=1e-7) if |dx| <= sqrt(2)+eps and |dy| <= sqrt(2)+eps.
    std::vector<int> order(static_cast<size_t>(n));
    for (int64_t i = 0; i < n; i++) order[static_cast<size_t>(i)] = static_cast<int>(i);
    std::sort(order.begin(), order.end(), [&](int a, int b) {
        return sqs[a].x < sqs[b].x;
    });

    const double REACH = 1.42; // > sqrt(2) + 1e-7
    const double REACH2 = (std::sqrt(2.0) + 2.0 * EPS) * (std::sqrt(2.0) + 2.0 * EPS);
    std::multiset<std::pair<double, int>> active;
    size_t left = 0;

    for (size_t idx = 0; idx < static_cast<size_t>(n); idx++) {
        int i = order[idx];
        const Square& A = sqs[i];
        while (left < idx && A.x - sqs[order[left]].x > REACH) {
            int rm = order[left++];
            auto it = active.find({sqs[rm].y, rm});
            if (it != active.end()) active.erase(it);
        }
        auto it = active.lower_bound({A.y - REACH, -1});
        for (; it != active.end() && it->first <= A.y + REACH; ++it) {
            const Square& B = sqs[it->second];
            double dx = B.x - A.x;
            double dy = B.y - A.y;
            if (dx * dx + dy * dy >= REACH2) continue;
            double c = std::fabs(A.cs * B.cs + A.sn * B.sn);
            double s = std::fabs(-A.cs * B.sn + A.sn * B.cs);
            double rad = 0.5 * (1.0 + c + s);
            double p1 = std::fabs(dx * A.cs + dy * A.sn);
            double p2 = std::fabs(-dx * A.sn + dy * A.cs);
            double p3 = std::fabs(dx * B.cs + dy * B.sn);
            double p4 = std::fabs(-dx * B.sn + dy * B.cs);
            double gap = std::max({p1, p2, p3, p4}) - rad;
            if (gap < -EPS) fail_zero("Interior overlap between two squares");
        }
        active.insert({A.y, i});
    }

    int64_t rt = static_cast<int64_t>(std::llround(std::sqrt(static_cast<double>(n))));
    bool is_square = (rt * rt == n);
    if (is_square) {
        double pts = (L <= static_cast<double>(rt) + 1e-12) ? 100.0 : 0.0;
        emit_points(pts);
    }

    // Non-square n: read s(n) from reference file
    double s_n = 0.0;
    {
        BoundedReader ref(argv[3], 1ULL << 20);
        if (!ref.isOpen() || !ref.readDouble(s_n) || s_n <= 0.0) {
            // Fallback only if reference file is absent/empty
            s_n = std::ceil(std::sqrt(static_cast<double>(n)));
            std::fprintf(stderr, "WARNING: reference missing, falling back to ceil(sqrt(n))\n");
        }
    }

    double pts = 0.0;
    if (L == 0.0) {
        pts = 100.0;
    } else {
        double Lx = 60.0 * s_n / L;
        if (Lx <= 60.0) {
            pts = Lx;
        } else {
            double r = s_n / L;
            pts = std::min(100.0, 60.0 + std::log(r));
        }
    }
    emit_points(pts);
}
