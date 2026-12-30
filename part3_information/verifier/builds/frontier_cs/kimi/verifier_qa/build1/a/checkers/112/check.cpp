#include "../common.hpp"

int main(int argc, char** argv) {
    try {
        if (argc != 4) return emit_points(0);
        std::ifstream input(argv[1]);
        int count;
        if (!(input >> count) || count < 2 || count > 1000) return emit_points(0);
        std::vector<char> data;
        if (!load_output(argv[2], data)) return emit_points(0);
        TokenReader reader(data);
        double claimed;
        if (!reader.real(claimed) || claimed < 0) return emit_points(0);
        std::vector<std::array<long double, 3>> points(count);
        for (auto& point : points) {
            for (long double& coordinate : point) {
                double value;
                if (!reader.real(value)) return emit_points(0);
                coordinate = value;
            }
            const long double norm = point[0] * point[0] + point[1] * point[1] + point[2] * point[2];
            if (!std::isfinite(norm) || norm > 1.0L + 1e-9L) return emit_points(0);
        }
        if (!reader.finished()) return emit_points(0);
        long double actual_squared = std::numeric_limits<long double>::infinity();
        for (int first = 0; first < count; ++first) for (int second = 0; second < first; ++second) {
            long double distance = 0;
            for (int axis = 0; axis < 3; ++axis) {
                const long double delta = points[first][axis] - points[second][axis];
                distance += delta * delta;
            }
            actual_squared = std::min(actual_squared, distance);
        }
        const double actual = std::sqrt(static_cast<double>(actual_squared));
        if (std::abs(claimed - actual) > 1e-6 &&
            std::abs(claimed - actual) > 1e-6 * std::max(std::abs(claimed), std::abs(actual)))
            return emit_points(0);
        std::ifstream reference_file(argv[3]);
        double reference;
        if (!(reference_file >> reference) || !std::isfinite(reference) || reference <= 0) {
            std::cerr << "GRADER ERROR: missing or non-positive sphere reference\n";
            return 2;
        }
        const double low = 60.0 * claimed / reference;
        const double points_value = low <= 60.0 ? std::max(0.0, low) :
            std::min(100.0, 60.0 + std::log(claimed / reference));
        return emit_points(points_value);
    } catch (...) {
        return emit_points(0);
    }
}
