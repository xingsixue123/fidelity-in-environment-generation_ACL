#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>

static int fail(const std::string& message) {
    std::cerr << message << '\n';
    std::cout << "POINTS 0\n";
    return 0;
}

int main(int argc, char** argv) {
    if (argc != 4) return fail("wrong checker arguments");
    std::ifstream input(argv[1]);
    int n;
    if (!(input >> n) || n < 2 || n > 1000) return fail("bad input");
    std::ifstream output(argv[2], std::ios::binary | std::ios::ate);
    if (!output || output.tellg() > 8000000) return fail("output missing or too large");
    output.seekg(0);
    double claimed;
    if (!(output >> claimed) || !std::isfinite(claimed) || claimed < 0) return fail("bad claimed distance");
    std::vector<std::array<double, 3>> points(n);
    for (auto& point : points) {
        for (double& coordinate : point) {
            if (!(output >> coordinate) || !std::isfinite(coordinate)) return fail("bad coordinate");
        }
        double norm = point[0] * point[0] + point[1] * point[1] + point[2] * point[2];
        if (norm > 1.0 + 1e-9) return fail("point outside unit sphere");
    }
    std::string extra;
    if (output >> extra) return fail("extra output");
    double actual = 4.0;
    for (int i = 0; i < n; ++i) {
        for (int j = 0; j < i; ++j) {
            double distance = 0;
            for (int axis = 0; axis < 3; ++axis) {
                double delta = points[i][axis] - points[j][axis];
                distance += delta * delta;
            }
            actual = std::min(actual, distance);
        }
    }
    actual = std::sqrt(actual);
    if (std::abs(claimed - actual) > 1e-6 * std::max(1.0, std::abs(actual))) {
        return fail("claimed distance differs from actual distance");
    }
    std::ifstream reference_file(argv[3]);
    double reference;
    if (!(reference_file >> reference) || !std::isfinite(reference) || reference <= 0) {
        return fail("missing/invalid stored reference");
    }
    double low = 60.0 * claimed / reference;
    double score = low <= 60.0 ? low : std::min(100.0, 60.0 + std::log(claimed / reference));
    if (!std::isfinite(score)) return fail("non-finite score");
    std::cout << "POINTS " << std::max(0.0, score) << '\n';
}
