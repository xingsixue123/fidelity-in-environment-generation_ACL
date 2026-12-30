#include <algorithm>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <string>
#include <vector>

int main(int argc, char **argv) {
    if (argc != 4) {
        std::cout << "POINTS 0\n";
        return 0;
    }
    std::ifstream input(argv[1]), output(argv[2]), answer(argv[3]);
    if (!input || !output || !answer) {
        std::cout << "POINTS 0\n";
        return 0;
    }
    long long count;
    double baseline, stored;
    if (!(input >> count) || !(answer >> baseline >> stored) || count < 2) {
        std::cout << "POINTS 0\n";
        return 0;
    }
    std::vector<double> x(count), y(count), z(count);
    const double tolerance = 1e-12;
    for (long long i = 0; i < count; ++i) {
        if (!(output >> x[i] >> y[i] >> z[i]) || !std::isfinite(x[i]) ||
            !std::isfinite(y[i]) || !std::isfinite(z[i]) || x[i] < -tolerance ||
            x[i] > 1 + tolerance || y[i] < -tolerance || y[i] > 1 + tolerance ||
            z[i] < -tolerance || z[i] > 1 + tolerance) {
            std::cout << "POINTS 0\n";
            return 0;
        }
    }
    std::string extra;
    if (output >> extra) {
        std::cout << "POINTS 0\n";
        return 0;
    }

    double radius = std::numeric_limits<double>::infinity();
    for (long long i = 0; i < count; ++i) {
        radius = std::min(radius, x[i]);
        radius = std::min(radius, y[i]);
        radius = std::min(radius, z[i]);
        radius = std::min(radius, 1 - x[i]);
        radius = std::min(radius, 1 - y[i]);
        radius = std::min(radius, 1 - z[i]);
    }
    for (long long i = 0; i < count; ++i) {
        for (long long j = i + 1; j < count; ++j) {
            double dx = x[i] - x[j], dy = y[i] - y[j], dz = z[i] - z[j];
            radius = std::min(radius, 0.5 * std::sqrt(dx * dx + dy * dy + dz * dz));
        }
    }

    double points;
    if (stored <= baseline + 1e-15) {
        points = radius + 1e-18 >= stored ? 60.0 : 0.0;
    } else {
        double low = 60.0 * std::max(0.0, (radius - baseline) / (stored - baseline));
        if (low <= 60.0) {
            points = std::max(0.0, low);
        } else {
            points = std::min(100.0, 60.0 + std::log(radius / stored));
        }
    }
    std::cout << std::fixed << std::setprecision(12) << "POINTS " << points
              << '\n';
    return 0;
}
