#include "../common.hpp"
#include <cstdint>

using checker::Tokens;

double run(const char *inputPath, const char *outputPath, const char *) {
    std::ifstream input(inputPath);
    long long originalN, originalM;
    if (!(input >> originalN >> originalM)) return 0;
    long long n = originalN, m = originalM;
    bool transpose = n > m;
    if (transpose) std::swap(n, m);

    Tokens output(outputPath);
    long long k;
    if (!output.integerIn(k, 0, originalN * originalM)) return 0;
    std::size_t words = (m + 63) / 64;
    std::vector<std::uint64_t> grid(n * words, 0);
    for (long long i = 0; i < k; ++i) {
        long long row, column;
        if (!output.integerIn(row, 1, originalN) || !output.integerIn(column, 1, originalM)) return 0;
        if (transpose) std::swap(row, column);
        --row;
        --column;
        std::uint64_t &cell = grid[row * words + column / 64];
        std::uint64_t bit = 1ULL << (column % 64);
        if (cell & bit) return 0;
        cell |= bit;
    }
    if (!output.done()) return 0;
    for (long long first = 0; first < n; ++first) {
        for (long long second = first + 1; second < n; ++second) {
            int common = 0;
            for (std::size_t word = 0; word < words; ++word) {
                common += __builtin_popcountll(grid[first * words + word] & grid[second * words + word]);
                if (common >= 2) return 0;
            }
        }
    }
    double nn = static_cast<double>(originalN), mm = static_cast<double>(originalM);
    double bound = std::min({nn * std::sqrt(mm) + mm, mm * std::sqrt(nn) + nn, nn * mm});
    double upper = std::floor(bound);
    double low = 100.0 * std::min(1.0, std::max(0.0, static_cast<double>(k) / (1.5 * upper)));
    if (low <= 60.0) return low;
    return std::min(100.0, 60.0 + std::log(static_cast<double>(k) / (0.9 * upper)));
}

int main(int argc, char **argv) { return checker::entry(argc, argv, run); }
