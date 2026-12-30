#include "../common.hpp"
#include <vector>

struct Center {
    double x, y, z;
};

int main(int argc, char **argv) {
    try {
        if (argc != 4) return points(0);
        Tokens input(argv[1]), output(argv[2]);
        long long n;
        if (!input.open() || !output.open() || !input.integer(n) || n < 2 || n > 1000000) return points(0);
        std::vector<Center> centers(n);
        double radius = 1.0;
        for (long long i = 0; i < n; ++i) {
            Center &p = centers[i];
            if (!output.real(p.x) || !output.real(p.y) || !output.real(p.z) ||
                !std::isfinite(p.x) || !std::isfinite(p.y) || !std::isfinite(p.z)) return points(0);
            if (p.x < -1e-12 || p.x > 1.0 + 1e-12 || p.y < -1e-12 || p.y > 1.0 + 1e-12 ||
                p.z < -1e-12 || p.z > 1.0 + 1e-12) return points(0);
            radius = std::min(radius, std::min({p.x, 1.0 - p.x, p.y, 1.0 - p.y, p.z, 1.0 - p.z}));
        }
        if (!output.finished()) return points(0);
        double minimum_squared = std::numeric_limits<double>::infinity();
        for (long long i = 0; i < n; ++i) {
            for (long long j = i + 1; j < n; ++j) {
                double dx = centers[i].x - centers[j].x;
                double dy = centers[i].y - centers[j].y;
                double dz = centers[i].z - centers[j].z;
                double distance = dx * dx + dy * dy + dz * dz;
                if (distance < minimum_squared) minimum_squared = distance;
            }
        }
        radius = std::max(0.0, std::min(radius, 0.5 * std::sqrt(minimum_squared)));
        std::ifstream reference(argv[3]);
        double baseline, target;
        if (!(reference >> baseline >> target) || baseline < 0 || target <= 0) return points(0);
        if (target <= baseline + 1e-15) return points(radius + 1e-18 >= target ? 60 : 0);
        double lower = 60.0 * std::max(0.0, (radius - baseline) / (target - baseline));
        return points(maximize_score(radius, target, lower));
    } catch (...) {
        return points(0);
    }
}
