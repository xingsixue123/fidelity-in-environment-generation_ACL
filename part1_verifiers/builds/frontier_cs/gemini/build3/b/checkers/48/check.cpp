#include "reader.hpp"
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>

struct Pt3 {
    double c[3];
};

int main(int argc, char** argv) {
    if (argc < 4) fail_zero("Usage: check <in> <out> <ref>");

    BoundedReader in(argv[1], 512ULL << 20);
    if (!in.isOpen()) fail_zero("Cannot open input file");
    int64_t n = 0;
    if (!in.readInt64(n) || n < 2 || n > 1000000) fail_zero("Invalid n in input");

    BoundedReader out(argv[2], 256ULL << 20);
    if (!out.isOpen()) fail_zero("Cannot open output file");

    std::vector<Pt3> pts(static_cast<size_t>(n));
    double min_wall = 1e18;
    double cmin[3] = {1e18, 1e18, 1e18};
    double cmax[3] = {-1e18, -1e18, -1e18};
    const double COORD_TOL = 1e-12;

    for (int64_t i = 0; i < n; i++) {
        double x = 0.0, y = 0.0, z = 0.0;
        if (!out.readDouble(x) || !out.readDouble(y) || !out.readDouble(z)) {
            fail_zero("Missing or invalid coordinates");
        }
        if (x < -COORD_TOL || x > 1.0 + COORD_TOL ||
            y < -COORD_TOL || y > 1.0 + COORD_TOL ||
            z < -COORD_TOL || z > 1.0 + COORD_TOL) {
            fail_zero("Center outside [0, 1]^3");
        }
        pts[static_cast<size_t>(i)] = {{x, y, z}};
        min_wall = std::min({min_wall, x, 1.0 - x, y, 1.0 - y, z, 1.0 - z});
        for (int d = 0; d < 3; d++) {
            if (pts[i].c[d] < cmin[d]) cmin[d] = pts[i].c[d];
            if (pts[i].c[d] > cmax[d]) cmax[d] = pts[i].c[d];
        }
    }
    if (!out.expectEOF()) fail_zero("Extra trailing output");

    double rho = 0.0;
    if (min_wall > 0.0) {
        // Sort along the axis of widest spread for exact pruned closest-pair search
        int ax = 0;
        if (cmax[1] - cmin[1] > cmax[ax] - cmin[ax]) ax = 1;
        if (cmax[2] - cmin[2] > cmax[ax] - cmin[ax]) ax = 2;
        std::sort(pts.begin(), pts.end(), [ax](const Pt3& a, const Pt3& b) {
            return a.c[ax] < b.c[ax];
        });

        double best_d2 = (2.0 * min_wall) * (2.0 * min_wall);
        for (int64_t i = 0; i < n; i++) {
            double ai = pts[i].c[ax];
            for (int64_t j = i + 1; j < n; j++) {
                double da = pts[j].c[ax] - ai;
                if (da * da >= best_d2) break;
                double dx = pts[j].c[0] - pts[i].c[0];
                double dy = pts[j].c[1] - pts[i].c[1];
                double dz = pts[j].c[2] - pts[i].c[2];
                double d2 = dx * dx + dy * dy + dz * dz;
                if (d2 < best_d2) best_d2 = d2;
            }
            if (best_d2 == 0.0) break;
        }
        rho = std::min(min_wall, 0.5 * std::sqrt(best_d2));
    }

    double B = 0.0, R = 0.0;
    {
        BoundedReader ref(argv[3], 1ULL << 20);
        if (!ref.isOpen() || !ref.readDouble(B) || !ref.readDouble(R) || R <= 0.0) {
            int64_t k = static_cast<int64_t>(std::ceil(std::cbrt(static_cast<double>(n)) - 1e-12));
            while (k * k * k < n) k++;
            B = 1.0 / (2.0 * static_cast<double>(k));
            R = B;
            std::fprintf(stderr, "WARNING: reference missing, falling back to B=R=cubic\n");
        }
    }

    double score = 0.0;
    if (R <= B + 1e-15) {
        score = (rho + 1e-18 >= R) ? 60.0 : 0.0;
    } else {
        double L = 60.0 * std::max(0.0, (rho - B) / (R - B));
        if (L <= 60.0) {
            score = L;
        } else {
            double r = rho / R;
            score = std::min(100.0, 60.0 + std::log(r));
        }
    }
    emit_points(score);
}
