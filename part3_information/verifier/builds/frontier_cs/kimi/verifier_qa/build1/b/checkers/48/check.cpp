#include "../common.hpp"

#include <array>
#include <vector>

using checker::Tokens;

static long double rounded12(long double value) {
    return std::round(value * 1000000000000.0L) / 1000000000000.0L;
}

int main(int argc, char** argv) {
    if (argc < 3) return checker::reject("arguments");
    std::ifstream input(argv[1]);
    int n;
    if (!(input >> n) || n < 2) return checker::reject("input");
    Tokens output(argv[2]);
    std::vector<std::array<double, 3>> centers(n);
    long double boundary = 1;
    for (int i = 0; i < n; ++i) {
        for (int d = 0; d < 3; ++d) {
            if (!output.real(centers[i][d])) return checker::reject("coordinate format");
            double& x = centers[i][d];
            if (x < -1e-12 || x > 1 + 1e-12) return checker::reject("outside cube");
            x = std::max(0.0, std::min(1.0, x));
            boundary = std::min(boundary, static_cast<long double>(x));
            boundary = std::min(boundary, static_cast<long double>(1.0 - x));
        }
    }
    if (!output.done()) return checker::reject("trailing content");
    double minimumSquared = std::numeric_limits<double>::infinity();
    for (int i = 0; i < n; ++i) {
        for (int j = i + 1; j < n; ++j) {
            double dx = centers[i][0] - centers[j][0];
            double dy = centers[i][1] - centers[j][1];
            double dz = centers[i][2] - centers[j][2];
            minimumSquared = std::min(minimumSquared, dx * dx + dy * dy + dz * dz);
        }
    }
    long double rho = std::min(boundary, 0.5L * std::sqrt(static_cast<long double>(minimumSquared)));
    long long side = std::llround(std::cbrt(static_cast<long double>(n)));
    while (side * side * side < n) ++side;
    while ((side - 1) * (side - 1) * (side - 1) >= n) --side;
    long double baseline = rounded12(1.0L / (2 * side));
    long double reference = rounded12(1.0L / std::cbrt(4 * std::sqrt(2.0L) * n));
    if (reference <= baseline + 1e-15L)
        return checker::award(rho + 1e-18L >= reference ? 60 : 0);
    long double lower = 60 * std::max(0.0L, (rho - baseline) / (reference - baseline));
    return checker::award(checker::logarithmicScore(rho, reference, lower, true));
}
