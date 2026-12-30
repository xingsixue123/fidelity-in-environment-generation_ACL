#include <algorithm>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <string>
#include <vector>

static bool read_size(std::istream &in, int &value) {
    long long read_value;
    if (!(in >> read_value)) return false;
    if (read_value < 2 || read_value > 1000000) return false;
    value = static_cast<int>(read_value);
    return true;
}

int main(int argc, char **argv) {
    if (argc != 4) {
        std::cout << "POINTS 0\n";
        return 0;
    }
    std::ifstream input(argv[1]);
    std::ifstream output(argv[2]);
    int n;
    if (!read_size(input, n)) {
        std::cout << "POINTS 0\n";
        return 0;
    }
    std::vector<double> x(n), y(n), z(n);
    for (int i = 0; i < n; ++i) {
        if (!(output >> x[i] >> y[i] >> z[i]) || !std::isfinite(x[i]) || !std::isfinite(y[i]) || !std::isfinite(z[i])) {
            std::cout << "POINTS 0\n";
            return 0;
        }
        const double tolerance = 1e-12;
        if (x[i] < -tolerance || x[i] > 1.0 + tolerance || y[i] < -tolerance || y[i] > 1.0 + tolerance || z[i] < -tolerance || z[i] > 1.0 + tolerance) {
            std::cout << "POINTS 0\n";
            return 0;
        }
        x[i] = std::min(1.0, std::max(0.0, x[i]));
        y[i] = std::min(1.0, std::max(0.0, y[i]));
        z[i] = std::min(1.0, std::max(0.0, z[i]));
    }
    std::string extra;
    if (output >> extra) {
        std::cout << "POINTS 0\n";
        return 0;
    }
    double minimum_squared = std::numeric_limits<double>::infinity();
    for (int i = 0; i < n; ++i) {
        for (int j = i + 1; j < n; ++j) {
            double dx = x[i] - x[j], dy = y[i] - y[j], dz = z[i] - z[j];
            minimum_squared = std::min(minimum_squared, dx * dx + dy * dy + dz * dz);
        }
    }
    double boundary = std::numeric_limits<double>::infinity();
    for (int i = 0; i < n; ++i) {
        boundary = std::min({boundary, x[i], 1.0 - x[i], y[i], 1.0 - y[i], z[i], 1.0 - z[i]});
    }
    double radius = std::min(0.5 * std::sqrt(minimum_squared), boundary);
    std::string ref_name = std::string(argv[1]);
    size_t slash = ref_name.find_last_of('/');
    size_t dot = ref_name.find_last_of('.');
    std::string case_name = (slash == std::string::npos || dot == std::string::npos || dot < slash) ? "unknown" : ref_name.substr(slash + 1, dot - slash - 1);
    std::ifstream reference("ref/" + case_name + ".ref");
    double baseline, comparison;
    if (!(reference >> baseline >> comparison) || !std::isfinite(baseline) || !std::isfinite(comparison)) {
        std::cout << "POINTS 0\n";
        return 0;
    }
    double points;
    if (comparison <= baseline + 1e-15) {
        points = (radius + 1e-18 >= comparison) ? 60.0 : 0.0;
    } else {
        double linear = 60.0 * std::max(0.0, (radius - baseline) / (comparison - baseline));
        if (linear <= 60.0) points = linear;
        else points = std::min(100.0, 60.0 + std::log(radius / comparison));
    }
    points = std::max(0.0, std::min(100.0, points));
    std::cout << std::fixed << std::setprecision(12) << "POINTS " << points << "\n";
}
