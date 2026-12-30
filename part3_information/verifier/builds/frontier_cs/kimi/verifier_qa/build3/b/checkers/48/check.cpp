#include "../common.hpp"

using checker::Tokens;

struct Point { double x, y, z; };

double run(const char *inputPath, const char *outputPath, const char *referencePath) {
    std::ifstream input(inputPath);
    long long n;
    if (!(input >> n)) return 0;
    std::ifstream reference(referencePath);
    double baseline, target;
    if (!(reference >> baseline >> target)) return 0;
    Tokens output(outputPath);
    std::vector<Point> points(n);
    double radius = std::numeric_limits<double>::infinity();
    for (long long i = 0; i < n; ++i) {
        Point &p = points[i];
        if (!output.real(p.x) || !output.real(p.y) || !output.real(p.z)) return 0;
        if (p.x < -1e-12 || p.x > 1 + 1e-12 || p.y < -1e-12 || p.y > 1 + 1e-12 || p.z < -1e-12 || p.z > 1 + 1e-12) return 0;
        radius = std::min({radius, p.x, 1 - p.x, p.y, 1 - p.y, p.z, 1 - p.z});
    }
    if (!output.done()) return 0;
    double minimumSquared = std::numeric_limits<double>::infinity();
    for (long long i = 0; i < n; ++i) {
        for (long long j = 0; j < i; ++j) {
            double dx = points[i].x - points[j].x;
            double dy = points[i].y - points[j].y;
            double dz = points[i].z - points[j].z;
            minimumSquared = std::min(minimumSquared, dx * dx + dy * dy + dz * dz);
        }
    }
    radius = std::min(radius, 0.5 * std::sqrt(minimumSquared));
    if (target <= baseline + 1e-15) return radius + 1e-18 >= target ? 60.0 : 0.0;
    double low = 60.0 * std::max(0.0, (radius - baseline) / (target - baseline));
    if (low <= 60.0) return low;
    return std::min(100.0, 60.0 + std::log(radius / target));
}

int main(int argc, char **argv) { return checker::entry(argc, argv, run); }
