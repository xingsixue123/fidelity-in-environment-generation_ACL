#include "../common.hpp"
#include <vector>

int main(int argc, char **argv) {
    if (argc < 4) return points(0);
    FILE *input_file = std::fopen(argv[1], "rb");
    long long n;
    if (!input_file || std::fscanf(input_file, "%lld", &n) != 1 || n < 2 || n > 1000) return points(0);
    std::fclose(input_file);
    TokenReader reference_reader(argv[3], 1 << 20);
    double reference;
    if (!reference_reader.real(reference) || reference <= 0) {
        std::cerr << "GRADER FAILURE: missing or non-positive sphere reference\n";
        return 2;
    }
    TokenReader output(argv[2]);
    double claimed;
    if (!output.real(claimed) || claimed < 0) return points(0);
    std::vector<double> coordinates(3 * n);
    for (double &coordinate : coordinates) if (!output.real(coordinate)) return points(0);
    if (!output.finished()) return points(0);
    for (int i = 0; i < n; ++i) {
        double norm = coordinates[3*i] * coordinates[3*i] + coordinates[3*i+1] * coordinates[3*i+1] + coordinates[3*i+2] * coordinates[3*i+2];
        if (!std::isfinite(norm) || norm > 1.0 + 1e-9 * std::max(1.0, norm)) return points(0);
    }
    double actual_squared = std::numeric_limits<double>::infinity();
    for (int i = 0; i < n; ++i) for (int j = i + 1; j < n; ++j) {
        double dx = coordinates[3*i] - coordinates[3*j];
        double dy = coordinates[3*i+1] - coordinates[3*j+1];
        double dz = coordinates[3*i+2] - coordinates[3*j+2];
        actual_squared = std::min(actual_squared, dx*dx + dy*dy + dz*dz);
    }
    double actual = std::sqrt(actual_squared);
    if (std::abs(claimed - actual) > 1e-6 * std::max(1.0, std::abs(actual))) return points(0);
    double low = 60.0 * claimed / reference;
    double result = low <= 60.0 ? low : std::min(100.0, 60.0 + std::log(claimed / reference));
    return points(result);
}
