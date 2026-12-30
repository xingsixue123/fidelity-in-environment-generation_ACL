#include "safe_io.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>
#include <vector>

namespace {

constexpr double COORD_EPS = 1e-12;

struct Pt {
    double x, y, z;
};

} // namespace

int main(int argc, char** argv) {
    if (argc < 3) finish_points(0.0, "usage: checker <in> <out> [ref]");

    SafeReader in(argv[1]);
    if (!in.ok()) finish_points(0.0, "failed to open input");

    int64_t n = 0;
    if (!in.read_i64(n) || n < 2 || n > 1000000) {
        finish_points(0.0, "invalid n in input");
    }

    SafeReader out(argv[2]);
    if (!out.ok()) finish_points(0.0, "failed to open output");

    std::vector<Pt> pts(static_cast<size_t>(n));
    double min_wall = 1.0;

    for (int64_t i = 0; i < n; i++) {
        double x = 0.0, y = 0.0, z = 0.0;
        if (!out.read_double(x) || !out.read_double(y) || !out.read_double(z)) {
            finish_points(0.0, "missing or invalid coordinates");
        }
        if (x < -COORD_EPS || x > 1.0 + COORD_EPS ||
            y < -COORD_EPS || y > 1.0 + COORD_EPS ||
            z < -COORD_EPS || z > 1.0 + COORD_EPS) {
            finish_points(0.0, "coordinate outside [0, 1]");
        }
        double wx = std::max(0.0, std::min(x, 1.0 - x));
        double wy = std::max(0.0, std::min(y, 1.0 - y));
        double wz = std::max(0.0, std::min(z, 1.0 - z));
        min_wall = std::min({min_wall, wx, wy, wz});
        pts[static_cast<size_t>(i)] = {x, y, z};
    }
    if (!out.expect_eof()) {
        finish_points(0.0, "extra trailing tokens");
    }

    double rho = min_wall;
    if (rho > 0.0) {
        if (n <= 5000) {
            double min_d2 = std::numeric_limits<double>::infinity();
            for (size_t i = 0; i < static_cast<size_t>(n); i++) {
                double xi = pts[i].x, yi = pts[i].y, zi = pts[i].z;
                for (size_t j = i + 1; j < static_cast<size_t>(n); j++) {
                    double dx = xi - pts[j].x;
                    double dy = yi - pts[j].y;
                    double dz = zi - pts[j].z;
                    double d2 = dx * dx + dy * dy + dz * dz;
                    if (d2 < min_d2) min_d2 = d2;
                }
            }
            rho = std::min(min_wall, 0.5 * std::sqrt(min_d2));
        } else {
            // Exact sweep-line along x with dynamic pruning for large n
            std::sort(pts.begin(), pts.end(), [](const Pt& a, const Pt& b) {
                if (a.x != b.x) return a.x < b.x;
                if (a.y != b.y) return a.y < b.y;
                return a.z < b.z;
            });
            double best_d = 2.0 * min_wall;
            double best_d2 = best_d * best_d;
            for (size_t i = 0; i < static_cast<size_t>(n) && best_d > 0.0; i++) {
                double xi = pts[i].x, yi = pts[i].y, zi = pts[i].z;
                for (size_t j = i + 1; j < static_cast<size_t>(n); j++) {
                    double dx = pts[j].x - xi;
                    if (dx >= best_d) break;
                    double dy = pts[j].y - yi;
                    if (std::fabs(dy) >= best_d) continue;
                    double dz = pts[j].z - zi;
                    double d2 = dx * dx + dy * dy + dz * dz;
                    if (d2 < best_d2) {
                        best_d2 = d2;
                        best_d = std::sqrt(d2);
                    }
                }
            }
            rho = std::min(min_wall, 0.5 * best_d);
        }
    }

    // Read baseline B and comparison R from ref file
    double B = 0.0, R = 0.0;
    bool has_ref = false;
    if (argc >= 4) {
        SafeReader ref(argv[3]);
        if (ref.ok() && ref.read_double(B) && ref.read_double(R) && R > 0.0) {
            has_ref = true;
        }
    }
    if (!has_ref) {
        // Fallback: cubic grid baseline
        int64_t k = static_cast<int64_t>(std::ceil(std::cbrt(static_cast<double>(n)) - 1e-12));
        while (k * k * k < n) k++;
        B = 0.5 / static_cast<double>(k);
        R = B;
    }

    if (R <= B + 1e-15) {
        if (rho + 1e-18 >= R) {
            finish_points(60.0);
        } else {
            finish_points(0.0);
        }
    }

    double L = 60.0 * std::max(0.0, (rho - B) / (R - B));
    double P = 0.0;
    if (L <= 60.0) {
        P = L;
    } else {
        double r = rho / R;
        P = std::min(100.0, 60.0 + std::log(r));
    }
    finish_points(P);
    return 0;
}
